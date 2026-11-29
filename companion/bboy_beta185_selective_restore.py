"""B185: reuse B184 planner and B130 verified writers; optional extra final audit.
No changes to physical senders or before-restore capture. Drum changes retain full audit.
"""
from bboy_beta184_selective_restore import (
    Prepared,PreparedSong,ORDER,CONSENT,IDENTITY,need,sha,runtime_gate,
    selection,prepare,prepare_song_only,execute_song_only,verify_scope,verify_final,
    engine,reader,full,usb,song_reader,ram)

def execute(prepared,typed,*,confirm,progress=lambda *a:None,full_audit=False):
    """Explicit commit, using ONLY existing FM821 write-capable backends.

    Sound writes stop at verified readback and return a reboot checkpoint.
    Never silently send a song before reboot or alter an unchecked song.
    """
    runtime_gate()
    need(type(full_audit) is bool,"invalid verification option")
    need(isinstance(prepared,Prepared) and typed==CONSENT and callable(confirm),
         "explicit restore consent and physical confirmation required")
    p=prepared.plan;chosen=prepared.selected
    verify_scope(p,chosen)
    _,report=engine._verified_snapshot(p.folder)
    need(report["files"]==p.report["files"],"target sound source changed since preflight")
    full.verify(prepared.backup_path)
    need(sha(prepared.song)==prepared.source_digest,"target song changed")
    need(usb.probe_identity(p.port,p.port)==IDENTITY,"wrong live device")
    # Reconfirm current RAM record; user must not edit/swap after preflight.
    current,_=song_reader.get_from_device(p.port,p.port)
    need(current==prepared.previous_song,"saved song changed since preflight")
    if p.has_changes:
        report=engine.execute(p,engine.PHRASE,progress=progress,confirm=confirm)
        # Existing B130 executor validates each writer's exact target readback
        # and only returns after all planned operations completed.
        expected=["Sample "+s for s in p.changed_abc]
        if p.change_dx7:expected.append("DX7 + Bass")
        expected.extend("Drum %02d"%key for key in p.drum_keys)
        need(report.get("result")=="PROFILE_COMPONENTS_PHYSICALLY_READBACK_VERIFIED"
             and report.get("completed")==expected
             and report.get("physical_writes")==len(expected),
             "writer receipt differs from exact selected plan; STOP")
        audited=full_audit or bool(p.drum_plans)
        if audited:
            try:
                progress("Full independent post-restore audit",0,1)
                after=reader.read_connected(p.port,p.port,progress)
                verify_final(p,after)
            except Exception as exc:
                raise RuntimeError("Sound writes completed but full final readback failed; STOP. "
                    "Before Restore: "+str(prepared.backup_path)+"; "+str(exc)) from exc
        return {"status":"SOUNDS_VERIFIED_REBOOT_REQUIRED","completed":report["completed"],
                "changed_components_writer_readback_verified":True,
                "all_sound_components_readback_verified":audited,
                "unchanged_components_independently_reread":audited,
                "verification_scope":"full_independent" if audited else "changed_writers_only",
                "song_written":False,"song_pending":"song" in chosen,
                "previous_song_may_need_recall_after_reboot":"song" not in chosen,
                "backup":str(prepared.backup_path)}
    if prepared.song_change:
        need("song" in chosen,"unchecked song")
        ram.send_to_device(p.port,p.port,prepared.song,
                           lambda a,b:progress("Song RAM recall",a,b))
        actual,_=song_reader.get_from_device(p.port,p.port)
        need(actual==prepared.song,"song readback differs after recall; STOP, do not retry automatically")
        return {"status":"SONG_RAM_RECALL_VERIFIED","song_written":True,
                "backup":str(prepared.backup_path),"persistent_project_saved":False}
    return {"status":"ALREADY_MATCHES","song_written":False,"physical_writes":0,
            "backup":str(prepared.backup_path)}

