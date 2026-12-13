---
name: comad-brand-factory
description: 브랜드 전략·시각 자산·콘텐츠를 일관된 납품 패키지로 제작하고 실제 자산 QA와 체크섬을 검증한다. 단일 이미지 요청에는 적용하지 않는다.
---

# Brand factory
Use the requested deliverables as the scope; do not silently downgrade a full kit. Extract brand, audience, proposition, formats, quantities and restrictions from the conversation. Ask only for indispensable missing information. Choose a project output directory, then run `python3 scripts/brand_package.py scaffold <project>` relative to this skill. Scaffolding rejects symlinks in destination components (use a physical, resolved parent path) and preserves existing files and is not a finished brand strategy.

Fill `brief.md`, `brand-dna.md` and `DESIGN.md` with actual decisions: positioning, tone, exact color values, licensed/available fonts, composition, target channels and exclusions. Carry these decisions into each asset brief. Use installed `comad-taste`, `comad-image` (native imagegen), `comad-infographic`, `comad-motion`, or site-building skills according to the requested medium. Discover tools; do not assume Claude slash commands or missing Photoshop/video generation APIs. Never claim a template is a rendered asset.

Create originals under `assets/`. Inspect actual images, rendered pages, or decoded video frames and playback as appropriate. Verify text, brand consistency, dimensions, readability, cropping, defects and channel suitability. Record concrete findings and corrections. Copy only reviewed assets into `deliverables/`, preserving originals. A taste PASS is a documented visual judgment, not a checksum result. Apply the installed taste rubric if used; do not invent a score.

Write `brand-qa.json` separately from general project QA evidence:

```json
{"version":1,"assets":[{"path":"logo.png","sha256":"actual SHA-256 of deliverables/logo.png","qa":"PASS","taste":"PASS","evidence":"Viewed final PNG; recorded dimensions and legibility findings in taste-log.md","usage":"Primary logo for light backgrounds"}]}
```

Every shipped file needs an exact relative path, SHA-256, two PASS judgments, evidence and usage. If an asset changes, review it again and update the checksum. The helper validates the binding and existing nonempty file set; it cannot inspect image quality or establish legal clearance. Keep actual review notes in the project. Include requested licenses/attributions as reviewed delivery files.

Run `python3 scripts/brand_package.py package <project> --output <sibling-path.zip>`. It refuses missing/stale/failed QA, unshipped QA records, symlinks, existing archives, and reserved INDEX/MANIFEST names. The deterministic ZIP includes an index and a manifest with per-file checksums; stdout reports the archive checksum. Open the archive listing and report delivered count, link and any remaining limitations. Creating an archive does not upload or publish it.
