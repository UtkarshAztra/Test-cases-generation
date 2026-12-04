# Meeting 3 — Agent Construct: RAG Knowledge Engine + Test-Case Agent

| | |
|---|---|
| **Date** | 2026-12-01, 19:23 – 20:00 IST (~38 min) |
| **Participants** | **Lead** (requirements owner, drew the architecture) · **Developer** (you; owns the core agent) · **RAG Engineer** (owns the knowledge pipeline) |
| **Source** | Teams recording (`.mp4` in this folder), transcribed locally with Whisper `turbo` (faster-whisper, CPU int8) + screenshots of the draw.io board built live |
| **Diagram** | Built live in draw.io and saved as **"Agent Construct - RAG + …"** (`.drawio`); the Lead said they'll share it |
| **Transcript** | [`transcript.md`](transcript.md) |
| **Previous meetings** | [Meeting 2](../Meeting-2/meeting-context.md): inputs, outputs and QMetry template |

> Names are replaced with roles (organisation policy: no PII). Other colleagues appear as `[Teammate]`.

---

## 1. TL;DR

The test-case generator is split into **two workstreams**:

1. **Knowledge Engine (RAG pipeline)**, owned by the RAG Engineer. It ingests the requirement docs, Figma files, training materials and past test cases, then **extracts standard metadata** following a product hierarchy (an "ontology"). It writes each source as a **summarised markdown** file and serves it through **hybrid search**: hierarchical keyword/metadata search plus embeddings.
2. **Core Agent + integrations** (the "pink part" of the diagram), owned by you. A **Generation agent** takes context (a set of `.md` docs), the **playbook** and a **Jira user story**, and drafts test cases. A **Reflection agent** reviews them against rules and sends them back to be improved. You also own the **evaluation framework** (LLM-as-judge) and the **Jira ⇄ QMetry integration**.

The work happens on local machines and our own AWS so it doesn't wait on the client's infrastructure. The target is **end of December**, if infrastructure access arrives within about a week.

---

## 2. Target architecture (final diagram)

![Final ingestion & retrieval](images/03_final_ingestion_and_retrieval.png)
![Final generation & reflection](images/04_final_generation_and_reflection.png)

```mermaid
flowchart LR
  subgraph KB["Knowledge Engine (RAG Engineer)"]
    direction LR
    FRD[Functional Requirement Documents] --> MD
    FIG[Figma Files] --> MD
    TRN[Training materials] --> MD
    PTC[Past test cases] --> MD
    MD["Summarized markdown<br/>(Layout.md)"] --- META["Metadata: Product, Screens,<br/>functionalities, components,<br/>active / past"]
    META --> CH[Chunking] --> EMB[Embeddings] --> HS
    META --> KW["Keywords<br/>(hierarchical ontology)"] --> HS["Hybrid search<br/>(hierarchical search)"]
  end
  subgraph AG["Core Agent (Developer)"]
    direction LR
    HS --> CTX["Context<br/>(set of md documents)"]
    PB[playbook]
    JIRA[Jira] --> US[user story]
    CTX --> GEN[Generation]
    PB --> GEN
    US --> GEN
    GEN <--> REF[Reflection]
    GEN --> TC["Test case: Steps"] --> QM[QMetry]
  end
```

**Ontology / hierarchy** (the label above the retrieval boxes):
`Product → Modules → Pages / Screen → Functionalities / Actions / Components`

---

## 3. Workstream A: Knowledge Engine (RAG pipeline)

### 3.1 Sources (the knowledge base)
| Source | Notes |
|---|---|
| Functional requirement documents (PDFs) | Summarised into markdown |
| Figma files | Converted into a **layout** (see 3.3). Aurora has **no Figma files**, so use **screenshots** of the screens instead |
| Training materials | |
| Past test cases | Used mainly as **few-shot examples** (*"I wrote this test case for a similar module before"*) |

- **Storage for now:** treat a **local Windows folder** as the "object store". The upload UI comes later.
- **Data:** use **Aurora**. It already has a lot of documentation: UI and functionality docs per screen, plus overall product docs. Get it from `[Teammate]`, who wrote much of it.

### 3.2 Metadata extraction (do this first, consistently for every source)
*"If our search is always semantic, it will not work."* Define a **fixed metadata standard** and tag every document with:
- **Product** it belongs to (there are several products)
- **Module / page (screen)** it touches
- **Functionalities / actions** it describes
- **Components** it mentions
- **Status: active / past.** The latest Figma file or doc is active; older versions are kept but tagged *past* and shouldn't be used for generation.

Each document is tagged at the **most specific level it supports**: component/functionality → page → module → (worst case) product.

### 3.3 Summarised markdown
- Requirement docs → their own summary format.
- Figma → **`Layout.md`**: a fixed, simple format (descriptive text, YAML or JSON) that lists **every component on the screen, what it does, and where it sits** (left pane, top pane, bottom pane, and so on).
- The order (markdown first or metadata first) doesn't matter.

### 3.4 Ontology = hierarchy
Think of it as a folder tree:

```
Product (e.g. Aurora)
└── Module          (e.g. Planning, Demand / Supply Protection, Supply Planning)
    └── Page / Screen
        └── Functionality / Action   (fill form, save, reset state, navigate to next screen…)
            └── Component            (button, nav header, chevron, any UI element)
```

### 3.5 Retrieval: hybrid, hierarchical search
- **Keyword/metadata path (primary):** a user story carries metadata too (product, screen, feature). Resolve the story to a node in the hierarchy, then fetch every document tagged to that node, searching **top-down** (product → module → page → …). *"You already know what you're looking for."*
- **Embedding path (fallback/secondary):** chunk the docs, then embed them. Use embeddings to rank within a node that has many documents, or when the metadata doesn't help (edge cases).
- Output is **Context = a set of markdown documents**, passed to the agent.

### 3.6 Tech choices (from the meeting)
- **Start simple:** *"forget the ontology part, implement a simple hybrid search"* first, then layer the hierarchy on top.
- **Vector store:** the client's stack is unknown, so use **FAISS** (in-memory) or **pgvector** (run Postgres locally). The RAG Engineer has used Qdrant before. Chroma was also mentioned.
- **Reference for later:** **NVIDIA `auto-ontology`** on GitHub, a Python framework for semantic, graph-based reasoning layers. Flagged as *"a little complex"*; understand ontologies before using it.
  ![auto-ontology](images/05_reference_nvidia_auto_ontology.png)
- **Models:** already available through **Databricks** or **Bedrock**.

### 3.7 Refresh strategy
- **Now:** a **one-time static build** of the pipeline. No real-time Jira link is needed. Historical test cases can be exported once (for example as JSON) and saved.
- **Later:** an **incremental refresh**, roughly monthly. FRDs, Figma and training materials change over time, so tag new versions and update the embeddings and keywords. This still doesn't need a live integration.

---

## 4. Workstream B: Core Agent, evaluation and integrations (Developer)

### 4.1 Generation agent
Inputs:
- **Context**: a set of markdown docs from the retriever. Where they came from doesn't matter.
- **Playbook**: the test-writing rules.
- **User story**: from **Jira**.

Output: **test cases with steps**. Steps must be *"as detailed as possible so that anyone who doesn't know the application can log in and follow them."*

### 4.2 Reflection agent
- Reviews the generator's output **against the rules/playbook**: missing detail, hallucinations, coverage gaps.
- Sends feedback to the generator to improve it (the **Generation ⇄ Reflection** loop).

### 4.3 Evaluation framework
- Set up an **evaluation layer**: **LLM-as-judge**, with a framework such as DeepEval mentioned.
- Define criteria. For example: test steps are clear; test cases are detailed enough; plus the right amount and coverage.

### 4.4 Integrations
- **Jira (real-time):** the user asks for test cases for a story, or for every story under a feature. The agent pulls them **live** from Jira.
  - The client Jira account (org-managed) **can't create API keys**. Build and test against **our own Jira / Atlassian account** instead.
- **QMetry:** push the generated test cases.
  - QMetry is available both as **QTM4J**, an app inside Jira, and as a standalone product. There's a **14-day free trial**.
  - The RAG Engineer tried connecting Jira to standalone QMetry and couldn't get it to work.
  - `[Teammate]` has a QMetry account from an earlier POC. Check with them; the team planned to discuss it in person on Thursday.
- The Lead said **"QMetry ⇄ Jira is important"**: get it working first.

### 4.5 Current status (what you reported)
- Working in Claude Code on the **input** side (login page and Supply Protection page).
- Of 11 open questions to the team, 3 remain. Follow up with `[Teammate]`.

---

## 5. Ownership

| Area | Owner |
|---|---|
| Knowledge Engine: ingestion, metadata/ontology, summarised markdown, hybrid search | **RAG Engineer** |
| Core agent: generation + reflection | **Developer** |
| Evaluation framework (LLM-as-judge) | **Developer** |
| Jira real-time integration + QMetry push | **Developer** (the RAG Engineer shares what they've tried) |
| Help with the pipeline after the agent is done | **Developer** joins the **RAG Engineer** |
| Testing harness (rudimentary) | **Lead** said they'd push it "today" |
| SharePoint for shared docs | Set up with `[Teammate]` |

The Lead said not to block on each other: *"Make sure you get the context and start generating test cases… when [the RAG layer] is built, it will add more context or improve accuracy."*

---

## 6. Roadmap and timeline

1. **Test-case generation**, this project, is the current priority.
2. **UI testing automation** comes next. The existing UI testing module has no context and *"starts from zero."* The same RAG layer will become its foundation.
3. **Self-healing tests** come later and will also be built on the RAG layer.

- **Target:** **end of December**, *if* access to the client's core/cloud infrastructure arrives within about a week.
- **Mitigation:** build and test **locally** (we have LLM access) or on **our AWS account** (we have credits), then move over once access is granted.
- The frontend is expected to be quick. Most of the effort is in the AI, backend and integration work.

---

## 7. Action items

**Developer (you)**
- [ ] Build the **Generation agent** (context + playbook + user story → test cases with detailed steps).
- [ ] Build the **Reflection agent** (rule-based review loop).
- [ ] Set up the **evaluation framework** (LLM-as-judge with defined criteria).
- [ ] Set up the **Jira integration** (real-time story fetch) on our own Jira/Atlassian account. Check the Jira invite for the internal account.
- [ ] Set up the **QMetry integration** (QTM4J trial / the POC account from `[Teammate]`). Discuss on Thursday.
- [ ] Close the last 3 of the 11 open questions on the login and Supply Protection pages.
- [ ] Afterwards, help with the RAG pipeline.

**RAG Engineer**
- [ ] Write up an approach first, then build it.
- [ ] Define the **metadata standard** and the **hierarchy** (Product → Module → Page → Functionality/Action → Component).
- [ ] Build extraction → summarised markdown (`Layout.md` for screens) → chunking/embeddings + keyword index → **hybrid search** (FAISS or pgvector).
- [ ] Collect **Aurora docs** from `[Teammate]`. Use screenshots in place of Figma.
- [ ] Export historical test cases from Jira/QMetry once.
- [ ] Share whatever was tried on the Jira/QMetry connection with the Developer.

**Lead**
- [ ] Push the rudimentary testing harness.
- [ ] Share the "Agent Construct - RAG" draw.io diagram.

**Team**
- [ ] Create an internal **SharePoint** for shared docs.

---

## 8. Open questions

- What exactly is the metadata schema (field names, allowed values), and who keeps the module/page list for Aurora?
- What format should `Layout.md` use: descriptive text, YAML or JSON?
- Which retrieval stack: FAISS for the PoC versus pgvector? This depends on the client's stack.
- QMetry flavour: QTM4J (inside Jira) or standalone QMetry Cloud? The payloads differ (see [Meeting 2 §5](../Meeting-2/meeting-context.md)).
- Which evaluation criteria and thresholds count as "good enough"?

---

## 9. Screenshots (`images/`)

| File | What it shows |
|---|---|
| `01_inputs_to_layout_and_metadata.png` | First stage: 4 sources → summarised markdown → metadata |
| `02_full_pipeline_overview.png` | Full pipeline mid-meeting (agent box later renamed "Generation") |
| `03_final_ingestion_and_retrieval.png` | Final top half, with the ontology label |
| `04_final_generation_and_reflection.png` | Final bottom half: Jira → user story; context + playbook → Generation ⇄ Reflection → Test case |
| `05_reference_nvidia_auto_ontology.png` | NVIDIA auto-ontology repo, shown as a reference |

---

### Transcription notes
- On the board, "Hira" = **Jira** (typo). In the audio, "Q metric/Qumetri/cumulative" = **QMetry**, "rag/rap/brag/red" = **RAG**, "face" = **FAISS**, "QD rent" = **Qdrant**, "deeper framework" ≈ **DeepEval**, "onology" = **ontology**.
- The first ~20 s of the recording start mid-sentence: the timeline discussion was already under way.
