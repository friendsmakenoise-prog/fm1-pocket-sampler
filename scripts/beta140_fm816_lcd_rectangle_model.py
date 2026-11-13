#!/usr/bin/env python3
"""Read-only independent geometry model for FM816/B138 narrow dirty bands.

This is NOT the manufacturer's implementation. It intentionally starts from
FULL-WIDTH redraw unless a bounded rectangle is explicitly proven safe. It
does not link, patch, package, flash, access USB/MIDI/NOR, or draw to the LCD.
"""
from __future__ import annotations

from dataclasses import dataclass

WIDTH=240
HEIGHT=240
ROWS=16
BANDS=HEIGHT//ROWS
RGB565=2
FULL_WIDTH_PAYLOAD=WIDTH*ROWS*RGB565

@dataclass
class DirtyBands:
    left: list[int]
    right: list[int]

    @classmethod
    def empty(cls):
        return cls([WIDTH]*BANDS,[0]*BANDS)

    def mark_full_width_mask(self,mask:int):
        """Fail-closed for any existing BB903 invalidation without x proof."""
        if type(mask) is not int or mask<0 or mask>=(1<<BANDS):
            raise ValueError("invalid 15-strip mask")
        for b in range(BANDS):
            if mask & (1<<b):
                self.left[b],self.right[b]=0,WIDTH

    def mark_proven_rect(self,x:int,y:int,w:int,h:int):
        """Only already proven, bounded rectangles may be narrow."""
        if any(type(v) is not int for v in (x,y,w,h)):
            raise ValueError("noninteger rectangle")
        if not (0<=x<WIDTH and 0<=y<HEIGHT and 1<=w<=WIDTH-x
                and 1<=h<=HEIGHT-y):
            raise ValueError("unsafe or clipped rectangle must be audited first")
        for b in range(y//ROWS,(y+h-1)//ROWS+1):
            self.left[b]=min(self.left[b],x)
            self.right[b]=max(self.right[b],x+w)

    def rectangles(self):
        return [(self.left[b],b*ROWS,self.right[b]-self.left[b],ROWS)
                for b in range(BANDS) if self.right[b]>self.left[b]]

    def pixel_payload_bytes(self):
        return sum(w*h*RGB565 for _,_,w,h in self.rectangles())

    def take_band_for_dma(self,b:int):
        """Snapshot and clear BEFORE DMA; new edits while busy remain pending.

        This models the safe dirty-queue protocol only. In actual firmware,
        pixel-buffer lifetime and LCD completion require separate ownership
        checks before the renderer is permitted to reuse the DMA source.
        """
        if type(b) is not int or not 0<=b<BANDS:
            raise ValueError("invalid ready band")
        if self.right[b]<=self.left[b]:
            return None
        rect=(self.left[b],b*ROWS,self.right[b]-self.left[b],ROWS)
        self.left[b],self.right[b]=WIDTH,0
        return rect

def summarize_rectangles(rectangles):
    state=DirtyBands.empty()
    for r in rectangles:
        state.mark_proven_rect(*r)
    baseline=FULL_WIDTH_PAYLOAD*len(state.rectangles())
    optimized=state.pixel_payload_bytes()
    return {
        "full_width_bytes_for_same_dirty_bands":baseline,
        "rectangle_bytes":optimized,
        "bytes_avoided":baseline-optimized,
        "dirty_band_count":len(state.rectangles()),
        "only_pixel_payload":True,
        "no_firmware_changes":True
    }

def main():
    for label,rects in (
        ("one 40px status label",[(100,6,40,10)]),
        ("two intersecting 40px status labels",[(100,6,40,10),(125,10,40,8)]),
        ("full width waveform",[(0,64,WIDTH,64)])):
        data=summarize_rectangles(rects)
        print(label+":",data["rectangle_bytes"],"pixel bytes vs",
              data["full_width_bytes_for_same_dirty_bands"],"full-width bytes")
    print("OFFLINE PIXEL GEOMETRY MODEL ONLY. NO USB / NO NOR / NO FLASH / NO WRITES")

if __name__=="__main__":
    main()
