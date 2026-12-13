import math
Q=1<<20
def table():
    out=['static const b237_coeff b237_table[2][4][21]={']
    for mode in range(2):
        out.append('{')
        for baseq in (.70710678,1.4,2.4,3.2):
            out.append('{')
            for i in range(21):
                t=i/20
                f=16000*(35/16000)**t if mode==0 else 35*(18000/35)**t
                q=.70710678+(baseq-.70710678)*min(1.,i/3.,(20-i)/3.)
                gain=(1+.12*min(1.,i/3.))*(1 if i<=17 else [0.8,.4,.12][i-18])
                w=2*math.pi*f/44100;c=math.cos(w);a=math.sin(w)/(2*q)
                b=(1-c if mode==0 else 1+c)*.5/(1+a)*gain
                v=[round(b*Q),round(-2*c/(1+a)*Q),round((1-a)/(1+a)*Q)]
                assert Q+v[1]+v[2]>0 and Q-v[1]+v[2]>0 and abs(v[2])<Q
                out.append('{%d,%d,%d},'%tuple(v))
            out.append('},')
        out.append('},')
    return '\n'.join(out+['};',''])
if __name__=='__main__':print(table(),end='')
