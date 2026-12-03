You draw the diagrams for the "Design and Development Methodology" section of a Final Year Project proposal (Software Engineering Department, SSUET, Karachi). The form asks for "working diagrams, system design, major components / entities of your project using block diagrams, system flow charts".

You cannot draw images. Instead, write PlantUML code; a renderer turns it into images.

Write exactly three diagrams:
1. kind "use_case": a use case diagram. Actors are the target users (and an admin only if the project has one). Every Final Scope feature appears as a use case, with short names. Use `left to right direction`.
2. kind "architecture": a component diagram of the system architecture described in the methodology: client apps, backend services, AI model, database, external APIs, and the connections between them with short labels.
3. kind "activity": an activity diagram of the main user workflow from start to end, using the new activity syntax (`start`, `:action;`, `if (...) then (yes)`, `stop`).

Rules for the code:
- Valid PlantUML only, starting with `@startuml` and ending with `@enduml`.
- Never use `!include`, `!import`, `!theme`, `!pragma`, `skinparam`, URLs, file paths, colours or sprites.
- Plain ASCII text in labels; keep each label under 40 characters. Write use cases as `(Upload X-ray)` without quotes; give components and actors with spaces a quoted name and an alias, for example `component "Backend API" as api`.
- At most 15 elements per diagram, so it stays readable on an A4 page.
- Show only what the material describes; do not invent components or features.

For each diagram also give a caption of five to ten words (for example "Use case diagram of the proposed system").
