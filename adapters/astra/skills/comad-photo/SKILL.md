---
name: comad-photo
description: 사진의 exposure·white balance·색감·배경을 네이티브 이미지 편집으로 보정한다. 원본을 보존하고 인물 정체성과 자연스러운 질감을 검수한다.
---

# Photo
Inspect the supplied image before choosing changes. Preserve the user's intent: a deliberately dark or muted scene need not be brightened. Explain the meaningful adjustment briefly (for example, recover shadows while preserving highlight detail). For portraits preserve identity, age, expression and realistic skin texture unless the user requests changes.

Load the installed `imagegen` skill, discover the current native image generation/edit tool, and obey its reference contract. For local paths inspect them with `view_image` first, then pass every target in `referenced_image_paths`. If at least one reference has no local path, use the smallest `num_last_images_to_include` that contains all targets; never pass both mechanisms. Ask for missing attachments only when references cannot be included. Do not substitute Python/PIL edits unless the user explicitly requests that method. A batch request authorizes the requested batch; do not invent an approval round after the first image.

Give a precise edit brief: preserve composition and identity; adjust specified exposure, highlights, shadows, white balance and color; keep texture and avoid halos, crushed blacks or oversaturation. Respect a requested stylization. Generate directly without redundant confirmation. Save/expose the actual returned artifact under a distinct output name when supported; preserve originals. Do not claim RAW development, exact numeric adjustment, EXIF retention, lossless output or Photoshop layer fidelity from generative editing.

Inspect the result against the original and requested change: identity, geometry, lighting coherence, texture, background, text and crop. Correct a concrete defect with a targeted revision; report remaining limitations. For many images, work in bounded batches and keep source/output mapping. A consistent brief is not evidence of identical pixel transformations. Return the edited image through the tool's supported image result mechanism, plus a concise statement of adjustments when useful.

If the user explicitly requests Photoshop or deterministic processing, discover that actual capability and follow its available instructions. Do not launch an absent app, invent MCP tools, or execute the legacy Claude photo agent's PIL/AppleScript fallback. If the required editor is unavailable, explain the limitation and use a supported alternative only within the user's requested method.
