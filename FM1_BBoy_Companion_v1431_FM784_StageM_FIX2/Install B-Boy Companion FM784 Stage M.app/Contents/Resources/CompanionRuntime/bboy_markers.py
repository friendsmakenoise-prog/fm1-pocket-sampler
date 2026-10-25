"""Pure source-loop marker rules: no UI, audio output or hardware I/O."""
from __future__ import annotations
import math
MAX_SOURCE_SECONDS = 16.0
MIN_SELECTION_SECONDS = 0.020


def ensure_region(start:float, end:float, total:float)->tuple[float,float]:
    values=(start,end,total)
    if not all(math.isfinite(v) for v in values):
        raise ValueError('START, END and track duration must be finite numbers.')
    if total<=0:
        raise ValueError('Audio has no duration.')
    if start<0 or end>total+0.0005:
        raise ValueError(f'Markers must be within 0 and {total:.3f} seconds.')
    if end<=start or end-start<MIN_SELECTION_SECONDS-1e-7:
        raise ValueError('END must be at least 0.02 seconds after START.')
    if end-start>MAX_SOURCE_SECONDS+1e-7:
        raise ValueError('Maximum selectable source loop is 16 seconds.')
    return max(0.0,float(start)),min(float(total),float(end))


def clamp_moved(start:float,length:float,total:float)->tuple[float,float]:
    """Move selected region without changing its length."""
    if not all(math.isfinite(v) for v in (start,length,total)) or length<=0 or total<=0:
        raise ValueError('Invalid marker movement')
    length=min(length,total,MAX_SOURCE_SECONDS)
    start=max(0.0,min(start,total-length))
    return start,start+length


def click_start(current_start:float,current_end:float,clicked:float,total:float)->tuple[float,float]:
    """Primary click places START; relocate END only when necessary.

    A user clicking beyond the old END must be able to place a new START and
    then choose END, without needing to reverse the click order.
    """
    if not all(math.isfinite(v) for v in (current_start,current_end,clicked,total)) or total<MIN_SELECTION_SECONDS:
        raise ValueError('Invalid START marker or audio length.')
    clicked=max(0.0,min(clicked,total-MIN_SELECTION_SECONDS))
    if current_end-clicked>=MIN_SELECTION_SECONDS and current_end-clicked<=MAX_SOURCE_SECONDS:
        return ensure_region(clicked,current_end,total)
    previous=max(MIN_SELECTION_SECONDS,min(current_end-current_start,MAX_SOURCE_SECONDS,total))
    return ensure_region(clicked,min(total,clicked+previous),total)


def click_end(start:float,clicked:float,total:float)->tuple[float,float]:
    """Secondary click places END independently, respecting source length limits."""
    if not all(math.isfinite(v) for v in (start,clicked,total)):
        raise ValueError('Invalid END marker or audio length.')
    if clicked<=start+MIN_SELECTION_SECONDS-1e-8:
        raise ValueError('END must be after START. Left-click an earlier START first.')
    if clicked-start>MAX_SOURCE_SECONDS+1e-8:
        raise ValueError('Selection exceeds 16 seconds. Left-click a later START first.')
    return ensure_region(start,clicked,total)
