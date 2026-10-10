'''Actual patch_home_navigation applied to inherited C-function variants.'''
import ast, pathlib, unittest
P=pathlib.Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/build_beta641.py'

def harness():
    text=P.read_text();tree=ast.parse(text)
    lit={}
    for node in tree.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in {'HOME_NAV','HOME_ENTRY'}:
            lit[node.targets[0].id]=ast.literal_eval(node.value)
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='patch_home_navigation')
    def body(src,sig):
        starts=[];i=0
        while (i:=src.find(sig,i))>=0:
            after=i+len(sig)
            while after<len(src) and src[after].isspace():after+=1
            if after<len(src) and src[after]=='{':starts.append((i,after))
            i+=len(sig)
        if len(starts)!=1:raise SystemExit(f'Expected exactly one C function {sig}; found {len(starts)}')
        a,o=starts[0];depth=0
        for j in range(o,len(src)):
            if src[j]=='{':depth+=1
            if src[j]=='}':
                depth-=1
                if not depth:return src[a:j+1]
        raise SystemExit('Unbalanced C function')
    def once(src,old,new,label):
        if src.count(old)!=1:raise SystemExit(f'Invalid source anchor {label}: {src.count(old)}')
        return src.replace(old,new,1)
    scope=dict(func=body,once=once,HOME_CTRL='static void bb430_home_controls(void)',
       ENTER='static void bb430_enter_home_selection(uint32_t notes)',**lit)
    exec(compile(ast.get_source_segment(text,fn),str(P),'exec'),scope)
    return scope['patch_home_navigation'],scope

ENTRY='''static void bb430_enter_home_selection(uint32_t notes) {
if(bb430_home_sel==0u){bb430_page=BB430_PAGE_SAMPLER;}
else if(bb430_home_sel==1u){bb430_page=BB430_PAGE_SYNTH;}
else if(bb430_home_sel==2u){bb430_page=BB430_PAGE_DRUM;}
else {bb430_page=BB430_PAGE_MIXER;}
}'''
OLD='''static void bb430_home_controls(void) {
int32_t d=fm1_in.enc_steps[BB40_ENC_SELECT];
while(d>0) {bb430_home_sel=(bb430_home_sel+1u)%BB430_HOME_ITEMS;d--;bb430_mark_page();}
while(d<0) {bb430_home_sel=(bb430_home_sel+BB430_HOME_ITEMS-1u)%BB430_HOME_ITEMS;d++;bb430_mark_page();}
}'''
ALT='''static void bb430_home_controls(void) {
int32_t d=fm1_in.enc_steps[BB40_ENC_SELECT];
for(uint32_t e=0;e<FM1_NENC;e++)fm1_in.enc_steps[e]=0;
if(d>0)bb430_home_sel=(bb430_home_sel+(uint8_t)d)%4u;
if(d<0)bb430_home_sel=(bb430_home_sel+4u+(uint8_t)(-d))%4u;
if(d)bb903_mark_full();
}'''
class SafeHomeGuard(unittest.TestCase):
    def test_real_parent_layout(self):
        patch,scope=harness()
        s=patch('#define BB430_HOME_ITEMS 4u\n'+OLD+'\n'+ENTRY)
        self.assertIn('#define BB430_HOME_ITEMS 5u',s)
        self.assertEqual(scope['func'](s,scope['HOME_CTRL']),scope['HOME_NAV'])
        self.assertEqual(scope['func'](s,scope['ENTER']),scope['HOME_ENTRY'])
        self.assertNotIn('bb430_mark_page();}\nwhile',s)

    def test_other_redraw_strategy_is_allowed(self):
        patch,scope=harness()
        s=patch('#define BB430_HOME_ITEMS 4u\n'+ALT+'\n'+ENTRY)
        self.assertEqual(scope['func'](s,scope['HOME_CTRL']),scope['HOME_NAV'])
        self.assertEqual(scope['func'](s,scope['ENTER']),scope['HOME_ENTRY'])

    def test_missing_encoder_rejected(self):
        patch,_=harness()
        corrupt=ALT.replace('fm1_in.enc_steps[BB40_ENC_SELECT]','bad_encoder')
        with self.assertRaisesRegex(SystemExit,'invalid Home selector dependency'):
            patch('#define BB430_HOME_ITEMS 4u\n'+corrupt+'\n'+ENTRY)

    def test_missing_tile_mapping_rejected(self):
        patch,_=harness()
        corrupt=ENTRY.replace('bb430_home_sel==2u','bb430_home_sel==9u')
        with self.assertRaisesRegex(SystemExit,'inherited Home entry changed'):
            patch('#define BB430_HOME_ITEMS 4u\n'+OLD+'\n'+corrupt)

    def test_duplicate_encoder_rejected(self):
        patch,_=harness()
        corrupt=OLD.replace('int32_t d=fm1_in.enc_steps[BB40_ENC_SELECT];',
            'int32_t d=fm1_in.enc_steps[BB40_ENC_SELECT]+fm1_in.enc_steps[BB40_ENC_SELECT];')
        with self.assertRaisesRegex(SystemExit,'nonunique Home encoder read'):
            patch('#define BB430_HOME_ITEMS 4u\n'+corrupt+'\n'+ENTRY)

if __name__=='__main__':unittest.main()
