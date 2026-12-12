import math
Q=1<<20

def table():
    out=['/* Generated at 44100 Hz; Q20, RBJ low/high-pass. */','static const b237_coeff b237_table[2][4][21]={']
    for mode in range(2):
        out.append('{')
        for q in (.70710678,1.,1.41421356,2.):
            out.append('{')
            for i in range(21):
                f=(14000*(180/14000)**(i/20)) if mode==0 else (60*(7500/60)**(i/20))
                w=2*math.pi*f/44100;c=math.cos(w);a=math.sin(w)/(2*q);a0=1+a
                # Max 0.83dB passband gain; resonance is separate.
                gain=1+0.10*i/20
                b=(1-c if mode==0 else 1+c)*.5/a0*gain
                vals=[round(b*Q),round(-2*c/a0*Q),round((1-a)/a0*Q)]
                _,a1,a2=vals
                assert Q+a1+a2>0 and Q-a1+a2>0 and Q-a2>0 and Q+a2>0
                out.append('{%d,%d,%d},'%tuple(vals))
            out.append('},')
        out.append('},')
    return '\n'.join(out+['};',''])
if __name__=='__main__': print(table(),end='')
