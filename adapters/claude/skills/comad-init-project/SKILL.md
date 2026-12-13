---
name: comad-init-project
description: "새 프로젝트에 최소 Comad 작업 규약과 .comad 상태 구조를 추가한다. 프로젝트 초기화·Comad 부트스트랩 요청에 사용한다."
---

# comad-init-project
Inspect the chosen project before creating scaffolding. Identify its actual root, language, build commands, tests, deployment configuration, and existing AGENTS.md. An absent git repository is not a reason to initialize git unless the task calls for it.

Add only useful project-specific guidance: stack, verified local commands, important boundaries, and relevant file locations. Merge a clearly delimited Comad section into an existing AGENTS.md instead of replacing the user's instructions. Keep global model and runtime settings out of project instructions.

Create `.comad` subdirectories only when they have an immediate purpose. If verification evidence is requested, initialize it as PENDING or NOT_RUN until checks execute. Do not seed fake passing counts. Add narrowly scoped ignore entries for generated caches or transient artifacts without hiding source, review evidence, or existing tracked files.

Report what was detected, what was added, and commands that remain unverified. Do not install global hooks, copy private databases, enable scheduled jobs, or change production settings as a project bootstrap side effect. Re-running the bootstrap should preserve existing content and avoid duplicate sections.
