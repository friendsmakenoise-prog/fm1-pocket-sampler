"""Run an inherited hash-pinned source transformer under its own expected hash.

Beta 8.7.1 temporarily adapts the Beta 8.7 builder to produce FM-1_775.
Beta 8.7's patch/shadow functions dynamically read their module TARGET_SHA;
they must validate FM-1_773 *before* the Beta 8.7.1 edit is applied.
This context is narrow and always restores the outer target even on errors.
No firmware or device I/O occurs here.
"""

def run_parent_transform(parent_module, parent_target_sha, transform, source):
    previous = parent_module.TARGET_SHA
    try:
        parent_module.TARGET_SHA = parent_target_sha
        return transform(source)
    finally:
        parent_module.TARGET_SHA = previous
