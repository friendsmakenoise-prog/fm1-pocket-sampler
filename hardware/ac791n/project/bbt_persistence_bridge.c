/* FM-1_790 / Stage W: compact BBP2 + explicit FLASH recall.
 * Experimental write-capable firmware. Never install without binary audit.
 * Protected boot, musical engine and HOME RAM SAVE/LOAD remain intact.
 */
#ifndef BBT_FM787_AUTHORISE_STORE
#define BBT_FM787_AUTHORISE_STORE 0
#endif
static const char BB785_PERSISTENCE_MARKER[] __attribute__((used)) =
 "BB785 PERSISTENCE BRIDGE SAFE RAM 785";
static const char BB787_COMPACT_MARKER[] __attribute__((used)) =
 "BB787 BBP2 COMPACT SAVE LOAD WIRED NO PHYSICAL STORAGE 787";
typedef int (*bb787_write_cb)(void *ctx,const uint8_t *bytes,size_t n);
typedef int (*bb787_read_cb)(void *ctx,uint8_t *bytes,size_t cap,size_t *n);
typedef struct { void *ctx; bb787_read_cb read; bb787_write_cb write; } bb787_io_t;
/* Stage V callbacks use a project-only NOR driver, OTA access unchanged. */
static volatile bb787_io_t bb787_io = { 0, bbu_device_read, bbu_device_write };
static volatile uint16_t bb787_compact_bytes; /* tiny diagnostic size only */
static volatile int8_t bb787_store_result;
/* Ensure first SAVE after reboot is strictly newer than any stored song,
 * without requiring the user to LOAD that older song first. */
static void bb789_align_generation_before_save(void){
 bbu_io io;uint32_t next,desired;
 if(!flash_ok||bb430_seq_running||!bb40_audio_idle())return;
 io=bbu_make_io();
 if(bbu_next_generation(&io,&next)!=BBU_OK)return;
 desired=bb71_generation+1u;
 if(next!=desired && (uint32_t)(next-desired)<0x80000000u)
  bb71_generation=next-1u;
}
static void bb789_save_result(int wr,size_t n){
 bb71_status=(wr==(int)n)?6u:7u; /* only 6 is a verified NOR save */
 bb430_mark_page();
}


static int bb787_encode_legacy(uint8_t *dst,size_t cap,const uint8_t bank[32],
 uint32_t gen,const bbp2_section *sec,size_t count,size_t *written){
 bb71_section legacy[8]; size_t i;
 if(count!=8u)return BB71_BAD_ARGUMENT;
 for(i=0u;i<8u;i++){
  legacy[i].tag=sec[i].tag;
  legacy[i].bytes=sec[i].bytes;
  legacy[i].length=sec[i].length;
 }
 return bb71_encode(dst,cap,bank,gen,legacy,count,written);
}
static void bb787_sinks(bbp2_sink sinks[8]){
 sinks[0]=(bbp2_sink){1u,bb71d_seq,(uint16_t)sizeof(bb71d_seq),0u};
 sinks[1]=(bbp2_sink){2u,bb71d_drum,(uint16_t)sizeof(bb71d_drum),0u};
 sinks[2]=(bbp2_sink){3u,bb71d_sample,(uint16_t)sizeof(bb71d_sample),0u};
 sinks[3]=(bbp2_sink){4u,bb71d_synth,(uint16_t)sizeof(bb71d_synth),0u};
 sinks[4]=(bbp2_sink){5u,bb71d_mix,(uint16_t)sizeof(bb71d_mix),0u};
 sinks[5]=(bbp2_sink){6u,bb71d_globals,(uint16_t)sizeof(bb71d_globals),0u};
 sinks[6]=(bbp2_sink){7u,bb71d_bass,(uint16_t)sizeof(bb71d_bass),0u};
 sinks[7]=(bbp2_sink){8u,bb721_arp_bytes,(uint16_t)sizeof(bb721_arp_bytes),0u};
}
/* Save: only overwrite the RAM BBP1 record once an explicitly bound store
 * exists; the SOURCE data lives independently in Stage D scratch arrays.
 * Irrespective of store result, rehydrate BBP1 for Companion/USB. If the
 * rehydration fails, invalidate the RAM record; LIVE music is unaffected.
 */
static void bb785_save_after_snapshot(void){
 bb71_section views[8]; bb71_metadata meta;
 bbp2_sink sinks[8];bbp2_section sec[8];
 size_t i,compact=0u,restored=0u,original;int rc,wr;
 if(!bb71_record_valid || !bb787_io.write)return;
 original=bb71_record_size;
 if(original<BB71_HEADER_BYTES || original>BB721_WIRE_CAP ||
   bb71_decode(bb71_record,original,bb71_bank,views,8u,&meta)!=BB71_OK ||
   meta.section_count!=8u)return;
 bb787_sinks(sinks);
 for(i=0;i<8u;i++){
  if(views[i].tag!=sinks[i].tag || views[i].length>sinks[i].capacity)return;
  /* The Stage D scratch arrays are independent of bb71_record. */
  sec[i]=(bbp2_section){views[i].tag,sinks[i].bytes,views[i].length};
  if(!bb71_equal_bytes(views[i].bytes,sinks[i].bytes,views[i].length))return;
 }
 rc=bbp2_encode_sections(sec,8u,bb71_bank,meta.generation,
                           bb71_record,BB721_WIRE_CAP,&compact);
 if(rc==BBP2_NOT_SMALLER){
  /* Incompressible song: store exact BBP1 unchanged. */
  wr=bb787_io.write(bb787_io.ctx,bb71_record,original);
  bb787_store_result=(int8_t)(wr==(int)original?1:-1);
  bb787_compact_bytes=(uint16_t)original;
  bb789_save_result(wr,original);return;
 }
 if(rc!=BBP2_OK){bb787_store_result=-1;return;}
 bb787_compact_bytes=(uint16_t)compact;
 wr=bb787_io.write(bb787_io.ctx,bb71_record,compact);
 bb787_store_result=(int8_t)(wr==(int)compact?1:-1);
 bb787_sinks(sinks);
 rc=bbp2_rehydrate_inplace(bb71_record,compact,BB721_WIRE_CAP,sinks,8u,
                       bb71_bank,bb787_encode_legacy,&restored);
 if(rc!=BBP2_OK || restored!=original){
  bb71_record_valid=0u;bb71_record_size=0u;bb787_store_result=-2;
  bb71_status=4u;bb430_mark_page();
 }else{bb71_record_size=restored;bb789_save_result(wr,compact);}
}
/* FM-1_790 Stage W: HOLD SAVE means FLASH LOAD, never implicit RAM recall.
 * This operation is explicit and destructive to the TEMPORARY RAM snapshot,
 * but never touches musical state until Stage D validates the entire project.
 * A missing/invalid flash save reports LOAD FAILED; it must NOT silently
 * recall the old RAM snapshot or claim the flash load succeeded.
 * No additional large RAM allocation is introduced.
 */
static const char BB790_FLASH_LOAD_MARKER[] __attribute__((used))=
 "BB790 FLASH LOAD ALWAYS STORAGE 790";
static void bb785_load_or_restore(uint32_t notes){
 bbp2_sink sinks[8];size_t stored=0u,restored=0u;int rc;
 if(!bb71_snapshot_allowed(notes)){
  bb71_status=3u;bb430_mark_page();return;
 }
 if(!bb787_io.read){
  bb71_status=9u;bb430_mark_page();return;
 }
 /* An explicit FLASH LOAD replaces the RAM snapshot, even if one already
  * exists. Mark it invalid before touching the sole project record buffer.
  * On an I/O or format failure the LIVE beat remains as it was. */
 bb71_record_valid=0u;bb71_record_size=0u;
 rc=bb787_io.read(bb787_io.ctx,bb71_record,BB721_WIRE_CAP,&stored);
 if(rc!=0||stored<BB71_HEADER_BYTES||stored>BB721_WIRE_CAP){
  bb787_store_result=-3;bb71_status=9u;bb430_mark_page();return;
 }
 bb787_sinks(sinks);
 rc=bbp2_rehydrate_inplace(bb71_record,stored,BB721_WIRE_CAP,sinks,8u,
                         bb71_bank,bb787_encode_legacy,&restored);
 if(rc!=BBP2_OK||restored<BB71_HEADER_BYTES||restored>BB721_WIRE_CAP){
  bb787_store_result=(int8_t)rc;bb71_status=9u;bb430_mark_page();return;
 }
 bb71_record_size=restored;bb71_record_valid=1u;
 /* Full musical-state field checks still run in Stage D. Failed validation
  * cannot partially apply a project; do not leave an untrusted RAM record. */
 bb71_restore_snapshot(notes);
 if(bb71_status!=2u){
  bb71_record_valid=0u;bb71_record_size=0u;
  bb787_store_result=-4;bb71_status=9u;bb430_mark_page();return;
 }
 bb71_generation=(uint32_t)bb71_record[12u] |
    ((uint32_t)bb71_record[13u]<<8u) |
    ((uint32_t)bb71_record[14u]<<16u) |
    ((uint32_t)bb71_record[15u]<<24u);
 bb787_store_result=2;bb71_status=8u;bb430_mark_page();
}
