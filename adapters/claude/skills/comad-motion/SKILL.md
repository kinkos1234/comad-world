---
name: comad-motion
description: "짧은 모션 영상·MP4·GIF를 만든다. 장면 타임라인, 실제 렌더, 인코딩과 재생 검증이 필요한 영상 요청에 사용한다."
---

# comad-motion
Translate the message into a timed storyboard with scene duration, visual hierarchy, transition intent, and an ending. Match dimensions and pacing to the destination. Motion should explain hierarchy or physical behavior rather than decorate every element.

Inspect available rendering and encoding dependencies before choosing a pipeline. A local HTML/canvas animation, browser capture, and ffmpeg can produce a short video when installed; do not assume legacy wrapper scripts or global package paths exist. Use native image generation for requested new raster assets. Reuse supplied assets with their permissions intact and avoid invented licensing claims for music or effects.

Render deterministic scene timing and encode the requested format. Inspect representative frames, opening and ending, actual duration, dimensions, and audio behavior. For GIF output, check file size and loop transition. A working HTML animation is not proof that its exported MP4 is correct.

Keep source, generated assets, and exports together in the project output directory. Report the video artifact and any missing requested audio or rendering limitations. Do not install background schedulers or upload to social services as part of video creation.
