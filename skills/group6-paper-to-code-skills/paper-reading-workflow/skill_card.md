# Paper Reading Workflow

A reusable Codex workflow for deep-reading AI research papers and maintaining a local paper note repository.

The current default profile is optimized for latent reasoning, native modality reasoning, multimodal reasoning, visual reasoning, video understanding, implicit/continuous CoT, and related research. The workflow is intentionally lightweight: one Codex skill, one `.agent` workflow file, and one example note.

## What It Does

- Turns a paper title, URL, DOI, arXiv link, publisher page, GitHub artifact, or local PDF into a structured Chinese deep-reading note.
- Emphasizes the whole-paper picture, core problem, method mechanism, evidence artifacts, limitations, and research takeaways.
- Adds a sharp fact-grounded `毒舌评论` after the overview.
- Walks through the paper in its own order instead of producing a loose abstract-style summary.
- Tracks key figures, tables, equations, algorithms, datasets, metrics, ablations, and claims.
- Pays special attention to causal evidence for latent/native states, shortcut learning, benchmark leakage, evaluator bias, temporal/spatial grounding, and reproducibility.
- Updates local indexes conservatively when the target repository has them.
- Does not automatically commit, push, or sync to GitHub.

## Repository Layout

```text
.
├── .agent
├── LICENSE
├── README.md
├── examples/
│   └── arxiv-2026-lantern-latent-visual-structured-reasoning.md
└── skills/
    └── paper-deep-reading/
        ├── SKILL.md
        └── agents/
            └── openai.yaml
```

## Install

Install the Codex skill locally:

```bash
mkdir -p ~/.codex/skills
cp -R skills/paper-deep-reading ~/.codex/skills/
```

To use the workflow in a paper-reading repository, copy `.agent` into that repository root:

```bash
cp .agent /path/to/your-paper-reading-repo/.agent
```

The target repository usually contains:

```text
README.md
notes/
```

For latent and native modality reasoning work, notes are commonly written under:

```text
notes/latent_reasoning/
```

The skill can also choose focused directories such as `notes/multimodal_reasoning/`, `notes/video_understanding/`, or `notes/general_ai/` based on the paper topic and the existing repository layout.

## Usage

Ask Codex to read a paper:

```text
精读这篇论文：https://arxiv.org/abs/xxxx.xxxxx
```

```text
读一下 /path/to/paper.pdf，并整理到 notes/latent_reasoning/
```

```text
精读 LanteRn: Latent Visual Structured Reasoning
```

```text
比较这几篇 latent visual reasoning 论文，重点看 hidden/latent state 有没有因果证据。
```

## Note Style

The required note structure is embedded directly in:

[skills/paper-deep-reading/SKILL.md](skills/paper-deep-reading/SKILL.md)

The main sections are:

- `整体概要`
- `论文信息`
- `一句话总结`
- `核心问题`
- `核心做法`
- `主要结论`
- `适合记住的点`
- `毒舌评论`
- `论文按序解读`
- `图表说明`
- `不足与改进`

Use note names like `arxiv-2025-do-latent-tokens-think.md`, `iclrw-2026-lantern-latent-visual-structured-reasoning.md`, or `cvpr-2024-video-mme.md`.

See [examples/arxiv-2026-lantern-latent-visual-structured-reasoning.md](examples/arxiv-2026-lantern-latent-visual-structured-reasoning.md) for a compact example.

## Local Organization Policy

- Prefer editing an existing note over creating a duplicate for the same paper.
- Search `notes/`, `papers/`, `literature/`, and repository indexes before creating a new note.
- Choose the output directory from the paper topic and the existing repo layout.
- If metadata is uncertain, write `Unknown` or `TBD`; do not invent venue, code, datasets, or claims.
- Do not create or require `references/note-schema.md`.

## Git Policy

This workflow is conservative about Git operations:

- Do not automatically commit, push, or sync generated notes.
- Run `git status --short` only when it helps report touched files or the user asks.
- Stage, commit, or push only when the user explicitly asks for that Git operation.
- Never stage unrelated user changes.

## License

MIT
