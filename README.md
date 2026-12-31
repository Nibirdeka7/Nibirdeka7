<div align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/01-hero.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/01-hero-light.svg" /><img alt="So, what do you do? Nibir Deka, AI Systems and Backend" src="assets/01-hero.svg" width="860" /></picture>

<sub>Nibir Deka · 3rd-year CSE at NIT Silchar (CGPA 8.98) · LeetCode Knight (1966, 1,000+ solved) · Building AI agents, MCP servers, and backend systems.</sub>

<table><tr><td width="25%" align="center" valign="top"><a href="#round-1-agents-and-mcp"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/02a-nav-agents.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/02a-nav-agents-light.svg" /><img alt="ROUND 01 Agents &amp; MCP" src="assets/02a-nav-agents.svg" width="205" /></picture></a></td><td width="25%" align="center" valign="top"><a href="#round-2-backends-and-shipped-systems"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/02b-nav-systems.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/02b-nav-systems-light.svg" /><img alt="ROUND 02 Backends" src="assets/02b-nav-systems.svg" width="205" /></picture></a></td><td width="25%" align="center" valign="top"><a href="#round-3-experience-campus-and-dsa"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/02c-nav-experience.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/02c-nav-experience-light.svg" /><img alt="ROUND 03 Experience" src="assets/02c-nav-experience.svg" width="205" /></picture></a></td><td width="25%" align="center" valign="top"><a href="#round-4-quick-quiz-and-off-the-clock"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/02d-nav-human.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/02d-nav-human-light.svg" /><img alt="ROUND 04 Off the Clock" src="assets/02d-nav-human.svg" width="205" /></picture></a></td></tr></table>

<a href="https://github.com/Nibirdeka7/RailYatra"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/03-flagship.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/03-flagship-light.svg" /><img alt="Show me your best work: Rail Yatra" src="assets/03-flagship.svg" width="860" /></picture></a>

<sub>Rail Yatra · <a href="https://github.com/Nibirdeka7/RailYatra">Code</a> · <a href="https://nibirdeka.in/blog/rail-yatra-architecture">Architecture post</a></sub>

<table><tr><td width="50%" valign="top"><a href="https://github.com/Nibirdeka7/Saar"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/04a-project-saar.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/04a-project-saar-light.svg" /><img alt="Saar" src="assets/04a-project-saar.svg" width="420" /></picture></a><br /><sub><a href="https://github.com/Nibirdeka7/Saar">Code</a> · 6-node LangGraph RAG pipeline · hybrid BM25 + vector retrieval</sub></td><td width="50%" valign="top"><a href="https://github.com/Nibirdeka7/Twiggy"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/04b-project-twiggy.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/04b-project-twiggy-light.svg" /><img alt="Twiggy Genie" src="assets/04b-project-twiggy.svg" width="420" /></picture></a><br /><sub><a href="https://github.com/Nibirdeka7/Twiggy">Code</a> · Guarded FastAPI MCP commerce agent · India AI Open R2</sub></td></tr></table>

</div>

#### Round 1: Agents and MCP

<details>
<summary><strong>Q1. Rail Yatra: Why build an 8-tool MCP server alongside LangGraph instead of a basic chatbot?</strong></summary>
<br />

Booking logic lives in typed endpoints callable by both the LangGraph web agent and external clients like Claude or Cursor using MCP token access. That keeps rules consistent instead of trapping them inside a chat prompt. It accepts English and Hinglish inputs (`kal`, `parso`), runs fuzzy station search across routes such as New Bongaigaon, Guwahati, and Dibrugarh, applies lower-berth preferences for travelers aged 60 and above, and generates 5-minute booking previews before payment.

<details>
<summary><strong>Follow-up: How do you stop double-booking across overlapping route segments?</strong></summary>
<br />

Seat inventory uses per-segment tracking rather than whole-train locks. When a traveler starts checkout, the backend places a 10-minute hold tied to an idempotency key, waits for verified Razorpay webhooks, and triggers automated refunds on expiry or conflict. Full writeup: [rail-yatra-architecture](https://nibirdeka.in/blog/rail-yatra-architecture).

</details>
</details>

<details>
<summary><strong>Q2. Saar: How did benchmark accuracy move from 50% to 100%?</strong></summary>
<br />

Saar runs a 6-node LangGraph workflow with parent-child chunking, hybrid BM25 and vector retrieval, cross-encoder reranking, and deterministic code checks before returning an answer. Services ship with Docker and AWS ECR/EC2 CI/CD. Code: [Nibirdeka7/Saar](https://github.com/Nibirdeka7/Saar).

</details>

<details>
<summary><strong>Q3. Twiggy Genie: Why put confirmation_id and spend limits in backend code instead of trusting the LLM?</strong></summary>
<br />

Prompts cannot enforce money limits reliably. Checkout issues single-use, time-limited `confirmation_id` tokens hashed to exact cart contents, checks inventory with row-level locking, and requires an extra confirmation gate above Rs 2,000. Code: [Nibirdeka7/Twiggy](https://github.com/Nibirdeka7/Twiggy).

<details>
<summary><strong>Follow-up: What specific guardrails run before and after the agent acts?</strong></summary>
<br />

Requests pass through `action_grounding_guard`, `cart_mutation_guard`, `injection.py` regex sanitization, data tagging, and audit logging. It exposes a stateless Streamable HTTP MCP endpoint inside FastAPI and was shortlisted for Round 2 of India AI Open (AccioJob).

</details>
</details>

#### Round 2: Backends and Shipped Systems

<details>
<summary><strong>Q4. Klip: How does your video upload and streaming pipeline stay reliable?</strong></summary>
<br />

Klip sends uploads directly to Cloudflare R2 with presigned multipart URLs, tracks jobs through Express 5 and a Redis/BullMQ queue, transcodes adaptive fMP4 HLS segments with FFmpeg, persists metadata in Prisma/PostgreSQL, and verifies state transitions with HMAC-signed webhooks feeding a Next.js 16 frontend. Code: [Nibirdeka7/Klip](https://github.com/Nibirdeka7/Klip).

</details>

<details>
<summary><strong>Q5. Scaling-Train: How do 6 Node.js microservices handle booking consistency?</strong></summary>
<br />

An orchestrator Saga coordinates service steps with compensating actions, backed by PostgreSQL row-level locking. Station lookup uses Elasticsearch fuzzy search at under 15ms latency, Apache Kafka handles async events, and a Redis rate-limited API Gateway fronts incoming traffic. Code: [Nibirdeka7/Scaling-Train](https://github.com/Nibirdeka7/Scaling-Train).

</details>

<details>
<summary><strong>Q6. What else have you shipped with real users?</strong></summary>
<br />

- **CSS Olympics**: Built with React Native, React, Node.js, Express, MongoDB, Redis, and WebSockets; used by 350+ students with 100,000+ API calls and 60,000 Redis reads across a 3-day event.
- **MockMate**: [Live app](https://mockmate-pokh.vercel.app) · [Repo](https://github.com/Nibirdeka7/mockmate) · Next.js 14, TypeScript, Convex, n8n, Clerk, and ArcJet.
- **`@nibir_dev/authflow`**: [npm package](https://www.npmjs.com/package/@nibir_dev/authflow) · [Repo](https://github.com/Nibirdeka7/authflow) · zero-config Express.js and MongoDB auth package.

</details>

#### Round 3: Experience, Campus and DSA

<details>
<summary><strong>Q7. What have you built in internships and on campus?</strong></summary>
<br />

- **Research Intern, NIT Silchar x Nephrocare India** (Jun 2026 to Aug 2026, onsite): hemodialysis hardware telemetry WebSocket dashboards and RBAC portals for Patients, Doctors, and Technicians.
- **Software Development Intern, NGN Treemate Pvt. Ltd.** (Nov 2025 to Feb 2026, remote): `startupnortheast.in` connecting 100+ entrepreneurs across 8 Northeast Indian states, plus 10+ REST APIs using Node.js, Express, and Supabase RBAC.
- **Developer Wing Head, CSS NIT Silchar** (since Aug 2025): `css-nits.in` and `labs.css-nits.in` on AWS Amplify, Vercel, and AWS Bedrock; organized SynapseHack 36-hour hackathon for Tecnoesis 2026.
- **Moderator / Web Moderator, Coding Club and GDGC NIT Silchar** (since Aug 2025).

</details>

<details>
<summary><strong>Q8. Where do your competitive programming stats stand?</strong></summary>
<br />

- **LeetCode Knight**: rating 1966, 1,000+ DSA problems solved, ranked 694 / 37,940 in Weekly Contest 508.
- **Problem focus**: C++ solutions across dynamic programming, graphs, bitwise math, and combinatorics.
- **Hackathons**: Upskill India Hackathon National Finalist (IIT Bombay, Sep 2026); 1st place at CSS HACKS and UI/UX Hackathon (NIT Silchar, Apr 2025).

</details>

<div align="center">

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/05-skills-bars.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/05-skills-bars-light.svg" /><img alt="Have you really used all these? Language proof bars" src="assets/05-skills-bars.svg" width="860" /></picture>

<sub>Python in Saar and Twiggy · TypeScript in Rail Yatra and Klip · JavaScript in Scaling-Train · C++ in 1,000+ DSA problems</sub>

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/06-activity.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/06-activity-light.svg" /><img alt="119 active days and 448 contributions in the last year" src="assets/06-activity.svg" width="860" /></picture>

</div>

#### Round 4: Quick Quiz and Off the Clock

<details>
<summary><strong>Try guessing: what are my 3 default engineering rules? (click to reveal)</strong></summary>
<br />

1. Put rules in code, not just prompts.
2. Queue expensive calls early.
3. Write plainly.

</details>

<details>
<summary><strong>Learning.tsx · What am I digging into right now?</strong></summary>
<br />

Transformer internals (KV cache, GQA, RoPE, SFT loss masking, 4-bit QLoRA on Colab), C/C++ non-blocking event-loop servers using `poll`/`epoll` (inspired by Build Your Own Redis), vectorless tree retrieval (PageIndex), and open-source prep for GSoC 2027. Weekly notes live on `nibirdeka.in`.

</details>

<details>
<summary><strong>Artist.tsx · What do I do when I close VS Code?</strong></summary>
<br />

Hand-painting (including a coding and GitHub design painted onto a T-shirt), drawing, playing melodies on online harmoniums and keyboards, and badminton.

</details>

<div align="center">

<a href="https://linkedin.com/in/nibirdeka"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/07-cta.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/07-cta-light.svg" /><img alt="When can we talk? Open for 2027 Summer internships" src="assets/07-cta.svg" width="860" /></picture></a>

</div>

```bash
$ open nibirdeka.in  # interactive VS Code portfolio, terminal (Ctrl + `), Blog.md & Artist.tsx
```

<div align="center">

[Website](https://www.nibirdeka.in) · [Blog](https://nibirdeka.in/blog/rail-yatra-architecture) · [LinkedIn](https://linkedin.com/in/nibirdeka) · [LeetCode](https://leetcode.com/u/NibirDeka7/) · [Codeforces](https://codeforces.com/profile/NibirDeka) · [CodeChef](https://www.codechef.com/users/nibir_07)

</div>
