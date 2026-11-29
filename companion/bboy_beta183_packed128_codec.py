"""Offline B183 candidate payload only; no device API or wire negotiation."""
RAW=128
PACKED=147
FRAMED=162
EVENTS=(FRAMED+2)//3

def pack(raw):
    if not isinstance(raw,bytes) or len(raw)!=RAW:
        raise ValueError("expected exactly 128 raw bytes")
    out=bytearray()
    for start in range(0,RAW,7):
        group=raw[start:start+7]
        out.append(sum((v>>7)<<i for i,v in enumerate(group)))
        out.extend(v&127 for v in group)
    return bytes(out)

def unpack(encoded):
    if (not isinstance(encoded,bytes) or len(encoded)!=PACKED
            or any(v>=128 for v in encoded)):
        raise ValueError("invalid packed length or non-MIDI-safe byte")
    result=bytearray()
    pos=0
    while len(result)<RAW:
        n=min(7,RAW-len(result))
        mask=encoded[pos]
        if mask>>n:
            raise ValueError("noncanonical unused mask bits")
        result.extend(v|(((mask>>i)&1)<<7)
                      for i,v in enumerate(encoded[pos+1:pos+1+n]))
        pos+=n+1
    return bytes(result)
