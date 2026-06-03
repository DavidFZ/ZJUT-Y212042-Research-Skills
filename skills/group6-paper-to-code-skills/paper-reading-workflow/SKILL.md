---
name: paper-deep-reading
description: Deep-read papers about latent reasoning, native modality reasoning, multimodal reasoning, implicit/continuous CoT, video understanding, and related AI research; produce structured Chinese research notes with critical analysis. Use when the user provides a paper title, DOI, arXiv/publisher/GitHub/PDF URL, local PDF, or asks to 精读, 阅读, 整理, 总结, 复现, 归纳贡献, 分析实验, 批判性分析, 比较相关工作, 原生模态推理, 潜空间推理, latent reasoning, implicit CoT, continuous thought, 多模态推理, 视觉推理, 视频理解, 多模态大模型, or maintain a paper-reading repository.
---

# Paper Deep Reading

## Overview

Use this skill to turn a paper into a durable Chinese research note, not a loose summary. Prioritize factual grounding, explicit uncertainty, and connections to the user's existing paper-reading repository.

The note should feel ordered and easy to reread: first give the whole-paper picture, then a sharp judgment, then walk through the paper in its own order, then explain figures/tables, and finally discuss limitations and possible improvements.

Do not depend on external note-schema files. The required note structure is defined in this `SKILL.md`.

## Workflow

1. Resolve the paper source.
   - If the user gives a local PDF, read it directly.
   - If the user gives a URL, open or download the paper from that URL.
   - If the user gives only a title, search for an official source first: arXiv, publisher page, author page, DOI, conference page, project page, or author page.
   - When working inside a paper-reading repo, search `notes/`, `papers/`, `literature/`, and any existing index files for existing notes or local copies before creating a new note.
   - Record the source URL and local access path in the note.
   - If metadata is uncertain, mark it as `Unknown` or `TBD`; do not invent venue, year, code, dataset, or claims.

2. Extract core metadata.
   - Title, authors, affiliation if useful, venue/year, paper link, code link, dataset link, local PDF, scope/subfield, topic tags, and reading status.
   - Use narrow `Scope / Subfield` labels that match the paper, such as `Latent Reasoning`, `Implicit CoT`, `Continuous Thought`, `Native Modality Reasoning`, `Multimodal Reasoning`, `Visual Reasoning`, `Video Understanding`, `Long Video Understanding`, `Video QA`, `Temporal Reasoning`, `Interpretability`, `Robustness`, `Benchmark`, or `Instruction Tuning`.
   - Use tags only when supported by the paper. Good tags include `Latent Reasoning`, `Implicit CoT`, `Chain-of-Thought`, `Continuous Thought`, `COCONUT`, `Multimodal LLM`, `Vision-Language Model`, `Visual CoT`, `Native Modality`, `Temporal Reasoning`, `Causal Intervention`, `Shortcut Learning`, `OOD Robustness`, `Benchmark`, `Evaluation`, and `Interpretability`.

3. Read in three passes.
   - Pass 1: Abstract, introduction, and conclusion. Identify the problem, essential motivation, basic idea, claimed contributions, and main result. Distinguish the real pain point, missing capability, broken assumption, or research gap that makes the paper worth doing.
   - Pass 2: Method, assumptions, algorithms, system design, training data, objectives, definitions, and implementation details. Extract the paper's actual mechanism instead of paraphrasing only at a high level. Reconstruct how the basic idea could be derived from the motivation and then developed into the concrete method.
   - Pass 3: Evaluation, tables, figures, ablations, case studies, limitations, and related work. Check whether the experiments support the claims.

4. Extract evidence artifacts.
   - Inventory the paper's central figures, tables, equations, algorithms, and definitions.
   - Include the artifacts that carry the paper's main claims; if the user asks for exhaustive notes, include every figure, table, and important equation.
   - For formulas and algorithms, preserve the paper's notation and check variable meaning, ranges, missing operators, and consistency with surrounding text.
   - For tables and figures, state what each one is evidence for instead of only describing its appearance.

5. Position against prior work.
   - Identify the closest prior work and the paper's claimed delta.
   - Distinguish method novelty, setting novelty, data novelty, benchmark novelty, and finding novelty.
   - If the delta depends on recent work or post-publication impact, search current sources and cite them.

6. Run a critical synthesis pass.
   - Ask whether the work is convincing, useful, reproducible, and well-scoped.
   - Check the core questions: what problem is being solved, what prior practice failed to handle, what is new, who benefits, what can go wrong, what it costs to reproduce or deploy, and whether the experiments actually test the claim.
   - For latent reasoning and native modality reasoning papers, specifically ask whether the hidden/latent/native state has causal evidence, whether it is sample-specific, whether it resists shortcuts, and whether benchmark gains could come from answer priors, prompt format, data leakage, evaluator bias, or post-hoc framing.
   - Check whether the method really follows from the stated motivation, or whether the motivation is mostly post-hoc framing.
   - Keep attribution clear: separate what the authors demonstrate from what the reader concludes.
   - Convert the judgment into `毒舌评论` and `不足与改进`, not a separate generic review section.
   - If evaluating post-publication impact, adoption, or follow-up work, search the web in the same turn and cite the sources used. Do not cite impact from memory.

7. Write the note in Chinese using the required structure below.
   - Keep paper terms precise; preserve key English terms in parentheses when translation may lose meaning.
   - Separate the authors' claims from your analysis.
   - Prefer a clean reading flow over many small disconnected sections.
   - Make critique concrete. Avoid vague judgments like "实验不充分" unless you explain which claim is under-tested and what experiment would improve it.

8. Maintain local repository organization only when useful.
   - Prefer editing an existing note over creating duplicates for the same paper.
   - If the repo has an index and the user expects it to be maintained, update it conservatively.
   - Do not create or require `references/note-schema.md`.
   - Do not automatically commit, push, or sync to GitHub. Only run git commit/push when the user explicitly asks.

## Required Note Structure

Use this order for saved notes unless the user asks for another format:

```markdown
# 【VENUE YEAR】Paper Title

## 整体概要

### 论文信息

- **Title**:
- **Authors**:
- **Venue / Year**:
- **Paper**:
- **Code**:
- **Datasets**:
- **Local PDF**:
- **Scope / Subfield**:
- **Tags**:
- **Reading Status**:

### 一句话总结

### 核心问题

### 核心做法

### 主要结论

### 适合记住的点

## 毒舌评论

## 论文按序解读

### 1. Introduction / 引言

### 2. Background / Related Work / 背景与相关工作

### 3. Method / 方法

### 4. Experiments / 实验

### 5. Analysis / Ablation / Discussion / 分析与消融

### 6. Conclusion / 结论

## 图表说明

## 不足与改进

### 主要不足

### 可以改进的实验或方法

### 对我后续研究的启发

### 后续要追的问题
```

### Structure Guidance

- `整体概要` should be readable before the detailed sections. It should answer: this paper studies what, why it matters, how it works, what it proves, and what should be remembered.
- `毒舌评论` should be one sharp paragraph or 2-3 bullets. It must be more judgmental than the summary, but still evidence-based. Make the verdict sting without inventing defects or stating uncertain criticisms as facts.
- `论文按序解读` should follow the paper's own order. If the paper uses different section names, mirror the actual paper structure while keeping the same high-level sequence: introduction, background, method, experiments, analysis/discussion, conclusion.
- `Method / 方法` should explain how the basic idea becomes the concrete method. Ground this in the paper's text, related work, assumptions, ablations, or system constraints; if the logic is inferred, label it as inference.
- `Experiments / 实验` should focus on experiment design, datasets, metrics, baselines, and key results. Include exact numbers only when they carry a claim or make the conclusion easier to judge.
- `图表说明` should list important figures, tables, equations, and algorithms in paper order. For each artifact, say what it shows and what claim it supports.
- `不足与改进` should combine critique with next steps. Include limitations, missing ablations, reproducibility concerns, weak baselines, benchmark contamination, shortcut learning, evaluator uncertainty, deployment cost, and external validity only when relevant.

## Output Files

When the user wants notes saved in the current repo:

- Choose the note directory from the paper topic and existing repo layout. Prefer existing directories such as `notes/latent_reasoning/`; otherwise create a focused directory like `notes/multimodal_reasoning/`, `notes/video_understanding/`, or `notes/general_ai/`.
- Use filenames like `venue-year-short-title.md`, such as `arxiv-2025-do-latent-tokens-think.md`, `cvpr-2024-video-mme.md`, or `neurips-2026-paper-short-title.md`.
- Use a clear title prefix in the note title, such as `# 【arXiv 2025】Paper Title`.
- If the venue or year is unknown, use `tbd-short-title.md` and `# 【TBD】Paper Title`.
- Prefer editing an existing note over creating duplicates for the same paper.

## Quality Bar

- Do not rely on abstract-only summaries unless the paper cannot be accessed; state that limitation clearly.
- Do not overclaim novelty; describe novelty as the paper frames it and compare to related work when available.
- Do not omit assumptions when they materially affect correctness, evaluation fairness, temporal grounding, modality setup, generalization, deployment cost, or applicability.
- Preserve equations, algorithms, and important definitions when they are central to the paper.
- Preserve the evidence trail: key figures, tables, datasets, metrics, and ablations should be traceable to the claims they support.
- For latent reasoning and multimodal reasoning papers, be especially alert to unclear causal evidence, hidden shortcut reliance, benchmark leakage or contamination, weak temporal/spatial grounding, fragile evaluator design, and the gap between final-answer accuracy and actual reasoning.
- The final note should not feel like a pile of copied sections. It should read as one coherent guided walkthrough of the paper.
