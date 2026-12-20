# Fixtures

Unmodified upstream files: the exact bytes htpc-01's ComfyUI runs, before any local patch. They are
the "before" state for `files/htpc-01/comfyui/local-patches/patches/*.patch`, and the folder layout
mirrors `custom_nodes`.

| file | source | license |
| --- | --- | --- |
| `ComfyUI-Custom-Scripts/py/math_expression.py` | [pythongosssss/ComfyUI-Custom-Scripts](https://github.com/pythongosssss/ComfyUI-Custom-Scripts) at `609f3afaa74b2f88ef9ce8d939626065e3247469` | MIT, Copyright (c) 2023 pythongosssss |
| `ComfyUI_essentials/misc.py` | [cubiq/ComfyUI_essentials](https://github.com/cubiq/ComfyUI_essentials) at `9d9f4bedfc9f0321c19faf71855e228c93bd0dc9` | MIT, Copyright (c) 2023 Matteo Spinelli |

To refresh one after a pack update, replace it with the new upstream file and regenerate its patch.
Then run `.venv/bin/pytest tests/comfyui_local_patches/ -q`.
