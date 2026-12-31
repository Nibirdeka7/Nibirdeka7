<p align="center"><a href="https://www.nibirdeka.in"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/01-hero.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/01-hero-light.svg" /><img alt="So, what do you do? Nibir Deka, AI Systems and Backend" src="assets/01-hero.svg" width="860" /></picture></a></p>

<p align="center"><a href="https://github.com/Nibirdeka7/RailYatra"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/02-flagship.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/02-flagship-light.svg" /><img alt="Show me your best work: Rail Yatra" src="assets/02-flagship.svg" width="860" /></picture></a><br /><sub>Rail Yatra · <a href="https://github.com/Nibirdeka7/RailYatra">Code</a> · <a href="https://nibirdeka.in/blog/rail-yatra-architecture">Architecture post</a></sub></p>

<p align="center"><a href="https://github.com/Nibirdeka7/Saar"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/03a-saar.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/03a-saar-light.svg" /><img alt="Saar" src="assets/03a-saar.svg" width="48.5%" /></picture></a>&nbsp;&nbsp;<a href="https://github.com/Nibirdeka7/Twiggy"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/03b-twiggy.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/03b-twiggy-light.svg" /><img alt="Twiggy Genie" src="assets/03b-twiggy.svg" width="48.5%" /></picture></a></p>

<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/04-skills.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/04-skills-light.svg" /><img alt="Have you really used all these? Language proof bars" src="assets/04-skills.svg" width="860" /></picture></p>

<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/05-activity.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/05-activity-light.svg" /><img alt="119 active days in the last year" src="assets/05-activity.svg" width="860" /></picture></p>

<p align="center"><a href="https://linkedin.com/in/nibirdeka"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/06-cta.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/06-cta-light.svg" /><img alt="When can we talk? Open for 2027 internships" src="assets/06-cta.svg" width="860" /></picture></a></p>

<p align="center"><a href="https://www.nibirdeka.in"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/pill-website.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/pill-website-light.svg" /><img alt="Website" src="assets/pill-website.svg" width="89" /></picture></a>&nbsp;&nbsp;<a href="https://nibirdeka.in/blog/rail-yatra-architecture"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/pill-blog.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/pill-blog-light.svg" /><img alt="Blog" src="assets/pill-blog.svg" width="80" /></picture></a>&nbsp;&nbsp;<a href="https://linkedin.com/in/nibirdeka"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/pill-linkedin.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/pill-linkedin-light.svg" /><img alt="LinkedIn" src="assets/pill-linkedin.svg" width="96" /></picture></a>&nbsp;&nbsp;<a href="https://leetcode.com/u/NibirDeka7/"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/pill-leetcode.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/pill-leetcode-light.svg" /><img alt="LeetCode" src="assets/pill-leetcode.svg" width="96" /></picture></a>&nbsp;&nbsp;<a href="https://codeforces.com/profile/NibirDeka"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/pill-codeforces.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/pill-codeforces-light.svg" /><img alt="Codeforces" src="assets/pill-codeforces.svg" width="112" /></picture></a>&nbsp;&nbsp;<a href="https://www.codechef.com/users/nibir_07"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/pill-codechef.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/pill-codechef-light.svg" /><img alt="CodeChef" src="assets/pill-codechef.svg" width="96" /></picture></a></p>

<br />

<details>
<summary><sub>Deep dive: architecture notes, more projects &amp; experience</sub></summary>
<br />

**Architecture Notes**
- **Rail Yatra** ([Code](https://github.com/Nibirdeka7/RailYatra) · [Writeup](https://nibirdeka.in/blog/rail-yatra-architecture)): typed booking endpoints shared by the LangGraph web agent and an 8-tool MCP server (usable from Claude or Cursor). Supports English and Hinglish inputs (`kal`, `parso`), fuzzy station search (New Bongaigaon, Guwahati, Dibrugarh), lower-berth preferences for travelers aged 60+, 5-minute booking previews, per-segment seat tracking, 10-minute idempotent holds, verified Razorpay webhooks, and automated refunds on conflict or expiry.
- **Saar** ([Code](https://github.com/Nibirdeka7/Saar)): 6-node LangGraph RAG pipeline with parent-child chunking, hybrid BM25 and vector retrieval, cross-encoder reranking, and deterministic code checks that moved benchmark evals from 50% to 100%. Ships with Docker and AWS ECR/EC2 CI/CD.
- **Twiggy Genie** ([Code](https://github.com/Nibirdeka7/Twiggy)): stateless Streamable HTTP MCP endpoint inside FastAPI. Uses single-use `confirmation_id` tokens hashed to cart contents, row-level locking, an extra confirmation gate above Rs 2,000, `action_grounding_guard`, `cart_mutation_guard`, `injection.py` regex checks, and audit logging. Shortlisted for Round 2 of India AI Open (AccioJob).

**More Shipped Systems**
- **Klip** ([Code](https://github.com/Nibirdeka7/Klip)): Cloudflare R2 presigned multipart uploads, Express 5, Redis/BullMQ queue, FFmpeg adaptive fMP4 HLS segments, Prisma/PostgreSQL, HMAC-signed webhooks, Next.js 16.
- **Scaling-Train** ([Code](https://github.com/Nibirdeka7/Scaling-Train)): 6 Node.js microservices using an orchestrator Saga, PostgreSQL row-level locking, Elasticsearch fuzzy search (<15ms), Apache Kafka events, and a Redis rate-limited API Gateway.
- **CSS Olympics**: React Native, React, Node.js, Express, MongoDB, Redis, and WebSockets; 350+ students, 100,000+ API calls, and 60,000 Redis reads across a 3-day event.
- **MockMate** ([Live](https://mockmate-pokh.vercel.app) · [Code](https://github.com/Nibirdeka7/mockmate)): Next.js 14, TypeScript, Convex, n8n, Clerk, ArcJet.
- **`@nibir_dev/authflow`** ([npm](https://www.npmjs.com/package/@nibir_dev/authflow) · [Code](https://github.com/Nibirdeka7/authflow)): zero-config Express.js and MongoDB auth package.

**Experience &amp; Campus**
- **Research Intern, NIT Silchar x Nephrocare India** (Jun 2026 to Aug 2026, onsite): hemodialysis hardware telemetry WebSocket dashboards and RBAC portals for Patients, Doctors, and Technicians.
- **Software Development Intern, NGN Treemate Pvt. Ltd.** (Nov 2025 to Feb 2026, remote): `startupnortheast.in` connecting 100+ entrepreneurs across 8 Northeast Indian states; 10+ REST APIs with Node.js, Express, and Supabase RBAC.
- **Developer Wing Head, CSS NIT Silchar** (since Aug 2025): `css-nits.in` and `labs.css-nits.in` on AWS Amplify, Vercel, and AWS Bedrock; organized SynapseHack 36-hour hackathon for Tecnoesis 2026.
- **Moderator / Web Moderator**, Coding Club and GDGC NIT Silchar (since Aug 2025).

**Competitive Programming &amp; Recognition**
- **LeetCode Knight**: rating 1966, 1,000+ DSA problems solved, ranked 694 / 37,940 in Weekly Contest 508 (C++ focus on DP, graphs, bitwise, combinatorics).
- **Hackathons**: Upskill India Hackathon National Finalist (IIT Bombay, Sep 2026); 1st place CSS HACKS and UI/UX Hackathon (NIT Silchar, Apr 2025).

**Rules, Learning &amp; Off the Clock**
- **3 engineering rules**: (1) Put rules in code, not just prompts. (2) Queue expensive calls early. (3) Write plainly.
- **Learning.tsx**: transformer internals (KV cache, GQA, RoPE, SFT loss masking, 4-bit QLoRA on Colab), C/C++ non-blocking `poll`/`epoll` servers, vectorless tree retrieval (PageIndex), and GSoC 2027 prep.
- **Artist.tsx**: hand-painting (including a coding and GitHub design painted onto a T-shirt), drawing, online harmoniums and keyboards, and badminton.

</details>
<<<<<<< HEAD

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

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/06-activity.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/06-activity-light.svg" /><img alt="115 active days and 460 contributions in the last year" src="assets/06-activity.svg" width="860" /></picture>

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
=======
>>>>>>> 87529fd (refactor: minimalist borderless visual flow)
