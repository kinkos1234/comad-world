# Comad design principles for Astra

Adapted from the local Comad `comad-taste/references/design-dna.md` and `SKILL.md`, audited 2026-09-10. These are design starting points, not universal rules or verified claims about current brand websites. Existing user direction and accessibility needs take precedence.

## Choose one direction

| Direction | Useful setting | Specific starting decisions |
|---|---|---|
| Dark Product | Developer tools, product dashboards | Near-black canvas such as #0b0d11, subtle translucent borders, one restrained accent; show the actual product interface as the hero. |
| Light Editorial | Articles, premium portfolios, documentation | Warm paper #fbfbf9 and ink #1a1a18; a large opening statement, readable narrow text measure, generous section space, restrained dividers. |
| Warm Consumer | Consumer, education, wellness | Warm off-white, coral or deep teal accents, consistent soft corners, one purposeful spot illustration; friendly rather than childish copy. |
| Bold Statement | Campaigns, launches | A strict grid, one strong message, large confident typography, two or three colors and deliberate asymmetry. |
| Dense Utility | Administration, operations | Consistent compact rows, tabular numerals, functional state colors, keyboard access, restrained borders; density must remain readable. |
| Studio Brand-Editorial | Brand case studies, visual portfolios | One full-bleed identity reveal, large type, then logo, color, typography, and real applications; the work itself dominates rather than repeated generic cards. |

Use spacing and alignment to establish hierarchy before adding shadows or color. Keep identity tokens consistent. Brand mockups and realistic sample data must remain clearly distinguished from verified product claims. Never fabricate customer logos, metrics, or endorsements to make an artifact look credible.

For working interfaces, apply the [UI detail review](ui-detail-review.md) before discretionary polish. It covers information grouping, state-stable alignment, repeated row formats, readable type hierarchy, necessary overlay boundaries, and complete screen/state inventories. The video examples are contextual evidence, not universal pixel values or a reason to erase product identity.

## Concrete critique

Score each axis from one to five using the rendered artifact:

- Color: purposeful palette, readable contrast, consistent semantic meaning.
- Typography: hierarchy, line lengths, wrapping, language-appropriate fonts, accurate text.
- Space: alignment, rhythm, density, and breathing room suited to the artifact.
- Surfaces: borders, depth, imagery, and radii support rather than obscure content.
- Credibility: real or clearly labeled sample content, accurate information, working interactions.
- Distinction: a coherent recognizable choice grounded in the brief rather than generic decoration.

The working target is 24/30 with no axis below three. A score cannot excuse clipping, unreadable labels, incorrect data, or a broken primary interaction. State actionable defects, such as a caption wrapping into a chart or a modal trapping scroll; avoid vague requests to polish.

## Motion and implementation

Use motion to connect state changes and explain hierarchy. Dense tools often need only brief transitions; a brand reveal may justify a longer sequence. Respect reduced motion, maintain access to content without animation, and verify on the actual target. Transform and opacity often avoid layout work, but they do not guarantee a frame rate.

Check keyboard focus, error states, form labels, touch targets, narrow-screen overflow, and content loading. Avoid scroll hijacking and decorative effects that compete with the primary task. Use the project's existing animation technology unless a different choice is required by the brief.
