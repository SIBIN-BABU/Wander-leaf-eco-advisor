# Wander Leaf: An Eco-Travel Advisor — Conversational Agent for Sustainable Tourism Planning

> **Word budget (total ≤ 3,000, excludes cover, contents, references, appendices):**
> Introduction 250 · Literature Review 600 · Requirements 300 · Prototype & Design 450 ·
> Implementation 600 · Testing & Evaluation 450 · Deployment 200 · Conclusion 150.
>
> **Citations:** 16 of the 17 sources now use verified author names. Only ONE remains
> marked **‹AUTHOR›** — the Journal of Computer Information Systems nudging paper (2025),
> whose page is paywalled/bot-blocked. Open its link, use Google Scholar → Cite → Harvard,
> and replace the single ‹AUTHOR› tag (it appears once in the text and once in the
> reference list). Declare AI assistance on the ethics form.

---

## Introduction
*(≈255 words)*

Travel has never been easier to book, yet the environmental price of all that movement is
becoming harder to ignore. Tourism now accounts for roughly 8% of the world's
greenhouse-gas emissions, and that share has been rising faster than the global economy as
a whole (Lenzen et al., 2018). Plenty of people say they would like to travel more
responsibly, but they are seldom given the means to act on that wish at the very moment a
decision is made — when a hotel is picked or a flight is booked. Wander Leaf was built to
close that gap. It is a conversational agent that helps travellers plan low-carbon trips
by suggesting eco-certified places to stay, greener ways to get around and
community-focused experiences, while putting the approximate carbon cost of each option in
front of the user in plain language.

The aim of the project is to design, build and evaluate an advanced, context-aware chatbot
for sustainable tourism planning using the Rasa framework. To reach that aim, the work sets
out to review current thinking on travel chatbots, NLP and persuasive design; to define the
system's functional and non-functional requirements; to design adaptive conversation flows
and interface elements; to implement a working prototype linked to live carbon, flight and
hotel data; to test its accuracy and robustness; and to document a repeatable deployment.

Methodologically, the project follows a design-science approach. A focused literature
review shapes the requirements; the system is then built iteratively in Rasa with a custom
web interface and external APIs; and it is finally assessed using Rasa's own NLU and
dialogue tests, whose results feed back into a second round of refinement.

---

## Literature Review
*(≈600 words)*

It is hard to argue with the case for an eco-travel advisor. Travel is one of life's
great pleasures, but it comes at a real environmental cost: global tourism accounts for
about 8% of the world's greenhouse-gas emissions and has been rising faster than the
economy as a whole (Lenzen et al., 2018). That makes the everyday decisions travellers
take — where to stay, how to get there — a surprisingly powerful place to intervene. To
ground the design of Wander Leaf, this review looks at seventeen studies, most of them
published between 2023 and 2026, across four threads that matter to the project: how
conversational AI is being used in tourism, the NLP and large-language-model methods
behind it, how recommendation and interface design can bring sustainability to the
foreground, and what actually persuades people to travel more responsibly.

Systematic reviews of conversational AI in tourism agree that chatbots improve efficiency,
availability and personalisation, yet remain weak on complex multi-turn understanding,
trust and transparency, with research skewed toward adoption intention rather than design
quality (Prasanna et al., 2025; Alharbi et al., 2025). A 2026 bibliometric review confirms
rapid growth and a decisive shift toward generative-AI systems, raising new concerns about
accuracy and fairness (Aransyah et al., 2026), while demand-side work shows that users
disengage quickly when a bot misunderstands them or cannot escalate (Chen, 2025).
Sustainability,
notably, tends to be treated as a peripheral feature rather than a core conversational
concern — a gap this project addresses directly.

Technically, the field is moving from intent-classification pipelines toward grounded LLM
agents. The DIET architecture offers accurate, lightweight joint intent-and-entity
recognition suited to CPU deployment (Bunk et al., 2020) and remains a credible basis for
academic systems, as a recent Rasa-based service chatbot demonstrates (Rodrigues and
Fonseca, 2025). LLM research is instructive about the limits: the TravelPlanner benchmark
shows that LLM agents struggle to produce feasible itineraries unaided (Xie et al., 2024),
whereas grounding an agent in explicit user context markedly improves plan quality, with
users preferring personalised plans in up to 87.3% of cases (Singh et al., 2024); LLMs can
also reason about travel behaviour when given structured input (Mo et al., 2023). The
consistent lesson — that LLMs are reliable only when grounded — directly informs Wander
Leaf's hybrid design.

A focused literature on sustainable recommendation reinforces the project's core outputs.
A survey of sustainability-oriented recommenders maps how ecological objectives enter
ranking but warns of accuracy–impact trade-offs (Zhou et al., 2024); applied work
integrates CO₂ emissions into scoring and uses retrieval-augmented generation to ground
recommendations in verifiable data (Banerjee et al., 2024a); and a user-interface study
finds that how environmental information is displayed materially affects whether users
choose greener options (Banerjee et al., 2024b), echoing broader reviews of tourism
recommenders (Solano-Barliza et al., 2024). These findings validate Wander Leaf's weighted
carbon-price-preference scoring, colour-coded comparison cards and verified-data approach.

Because travel is hedonic, information alone rarely changes behaviour. Digital-nudging
research proposes layered, situational designs to encourage sustainable choices (Ni et al.,
2025), but cautions that the intention–behaviour gap is wide and that obtrusive nudges can
backfire (‹AUTHOR›, 2025). This supports the project's restrained strategy: ranking
low-carbon options first and framing them transparently rather than coercively. Finally,
the central ethical risk is greenwashing; a 2026 review finds that misleading green claims
erode trust and that transparency and verifiable certification are the key safeguards
(Onur et al., 2026), motivating Wander Leaf's source-labelled figures and reliance on
recognised certification schemes.

In synthesis, three gaps shape the contribution: sustainability is rarely a visible,
comparative part of the conversation (addressed through colour-coded carbon presentation,
following Banerjee et al., 2024b and Ni et al., 2025); ungrounded LLM generation is
unreliable (addressed through a Rasa core plus a grounded advisor, after Xie et al., 2024
and Singh et al., 2024); and transparency matters as much as capability (addressed through
anti-greenwashing safeguards). The main risks — over-reliance on single APIs, modest NLU
accuracy on small datasets (Bunk et al., 2020), and fluent-but-unverified LLM advice — are
each mitigated in the design and examined in the evaluation.

---

## Chapter 2 — Requirements Analysis
*(≈300 words)*

### 2.1 Functional requirements

Before any code was written, it was worth being clear about what the system actually had
to do. At its heart, Wander Leaf needs to hold a proper conversation that draws out a
traveller's plans, so the first requirement is an adaptive intake that gathers the
destination, the city they are leaving from, the dates, the budget and how much
sustainability matters to them — asked one step at a time rather than as a single
intimidating form. Because the advice depends on place, the bot also has to accept a
location by simple typing (a city name is enough), which it then turns into real distances
for its carbon estimates. It must pull together trustworthy information on eco-certified
hotels, low-carbon transport, local experiences and offset schemes, blending a verified
in-house dataset with live data drawn from external services. When a request grows too
complicated, the system needs to pass the traveller to a human advisor and carry the full
context across so nothing has to be repeated. Lastly, it needs sensible error recovery:
when a message is not understood, it should ask again, then offer clear options, and only
escalate as a last resort.

### 2.2 Non-functional requirements

How the system behaves matters just as much as what it does. The wording should stay plain
and the screen uncluttered so the user is never overwhelmed. It has to remain consistent
and keep working even when an outside service is unavailable, which is why every external
call degrades gracefully to local data. Speed matters too — the key interactions should
return in under three seconds, and the lightweight DIET pipeline was chosen with that in
mind. The interface should be usable with a screen reader, and, in line with GDPR, the
system stores no personal data, holding the conversation only in memory.

---

## Chapter 3 — Prototype and Interaction Design
*(≈450 words)*

### 3.1 Designing the conversation flows

Before building anything, the conversation itself was mapped out as a set of flows that
branch on what the traveller cares about. The overall architecture and the points where
the system talks to external services were sketched first (see Figure 1), followed by the
individual journeys a user might take. Three scenarios were used to stress-test the
design: a short city break, a rural eco-tour and a carbon-neutral business trip (Figures
2–4). Each flow shows how the dialogue adapts — for example, a traveller who says
sustainability matters a great deal is steered toward the greenest stays first, whereas a
budget-led traveller sees cheaper options rise to the top, even though both are looking at
the same underlying data. The flows also make the branching for error recovery and human
handover explicit, so the path from confusion to clarification to a real advisor is easy
to follow.

### 3.2 Building the high-fidelity prototype

Rather than stopping at static mock-ups, the design was taken straight to a working,
high-fidelity prototype: a custom web chat interface wired to the live Rasa back end via
its REST channel. This meant the interface could be tested against real bot responses
rather than placeholder content, which exposed practical issues — such as how best to
present several hotels at once — far earlier than a paper prototype would have.

### 3.3 Interface elements

Four concrete interface elements were designed around the project's goals. Quick-reply
buttons are generated dynamically from the database, so every covered destination appears
automatically and the user is also invited to type any other city (Figure 5). Hotel
results are shown as a horizontal, swipeable carousel of cards, each carrying its
certification, nightly price and a colour-coded carbon band — green, amber or red — so the
environmental cost is visible at a glance rather than buried in text (Figure 6). When a
high-emission option appears, a separate alert message is raised, pairing the warning with
a practical offset suggestion rather than simply colouring the card red (Figure 7).
Finally, when the conversation is escalated, a clear handover banner is pinned to the top
of the chat so the user is never left wondering whether a human is now involved (Figure 8).

Together these elements turn sustainability from a hidden filter into something the user
can see and compare in the moment of choosing — the central interaction-design aim of the
project. The colour-coded carbon card is driven directly by the score returned for each
option, and a small bar chart lets the traveller compare the carbon cost of flying,
driving, taking the bus or the train for the same journey, making the trade-offs concrete.

> **Figures to insert:** Fig 1 — architecture/integration diagram (`diagrams/architecture_and_integration.mermaid`); Figs 2–4 — the three scenario flow diagrams (`diagrams/flow_*.mermaid`); Fig 5 — destination quick-reply buttons (screenshot); Fig 6 — hotel carousel with colour-coded cards (screenshot); Fig 7 — high-emission alert (screenshot); Fig 8 — human-handover banner (screenshot). Place full-size diagrams in the Appendix and reference them here.

---

## Chapter 4 — Implementation: AI and NLP Techniques
*(≈600 words)*

### 4.1 Overall architecture

Wander Leaf is built on Rasa Open Source, which cleanly separates language understanding
(NLU) from dialogue management (Core). The web front end talks to the Rasa server over its
REST channel, and a separate Python action server carries out anything that needs logic or
an external call. This split matters: it lets the deterministic, well-tested parts of the
system stay in control of the conversation while the heavier work — API calls, scoring, an
LLM — is isolated where it can fail safely.

### 4.2 Natural-language understanding

Understanding is handled by Rasa's default DIETClassifier pipeline, which recognises the
user's intent and pulls out entities such as the destination, dates and budget in a single
lightweight model (Bunk et al., 2020). DIET was chosen deliberately over a heavier
transformer: it is accurate enough for the task yet fast on an ordinary CPU, which keeps
responses comfortably under three seconds. A `FallbackClassifier` flags low-confidence
messages so they can be routed to the error-recovery flow rather than being forced into
the wrong intent.

### 4.3 Dialogue management and the two-stage fallback

Conversation state is held in slots — destination, origin, dates, budget and
sustainability level — that persist across turns, and the multi-question trip intake is
implemented as a Rasa form. Stories and rules describe the expected paths, while a
dedicated fallback rule drives `action_default_fallback`. This fallback is deliberately
two-stage: a first low-confidence message is met with a plain request to rephrase; a
second triggers constrained quick-reply buttons; and only if the user is still stuck does
the system escalate to the human-handover action. This staged design keeps the bot from
either guessing wildly or giving up too soon.

### 4.4 Custom actions

The substantive work lives in `actions.py`. One action queries the Climatiq API for
real-time carbon emissions by transport mode, computing the journey distance from the
origin and destination coordinates so the figure reflects the actual route; if the API or
key is unavailable it falls back to standard DEFRA/IPCC emission factors, and every figure
is labelled with its source. A second action retrieves live flight prices and hotel
listings from the Travelpayouts (Aviasales and Hotellook) APIs, again degrading gracefully
to a curated, verified dataset when needed. A third ranks the retrieved options with a
weighted scoring function that combines carbon impact, price and the user's stated
sustainability preference, shifting the weights so that a sustainability-led traveller is
shown the greenest stays first. A fourth packages the full conversation context — collected
slots plus recent messages — for the human advisor. Crucially, each action wraps its
external calls in error handling with fallback messaging, so a failed request never breaks
the conversation.

### 4.5 The grounded LLM advisor

To handle open-ended questions ("is the train really greener than flying?"), an optional
LLM advisor was added through an OpenAI-compatible interface. Rather than letting it
free-generate, its prompt is grounded in the live trip context and the verified
eco-database, reflecting the evidence that LLMs are reliable only when constrained (Xie et
al., 2024; Singh et al., 2024). If no model key is present, the system simply falls back to
its rule-based replies, so the LLM enhances the experience without becoming a single point
of failure.

### 4.6 Frontend

The interface is a single-file web client using the Rasa REST channel. It renders the
structured payloads the actions emit — colour-coded hotel cards, the carbon card and
comparison chart, alerts and the handover banner — and generates quick-reply buttons
dynamically from the bot's responses, satisfying the brief's requirement that these
elements be wired to real bot data.

---

## Chapter 5 — Testing and Evaluation
*(≈450 words)*

### 5.1 NLU accuracy

The understanding model was evaluated with Rasa's built-in tooling using five-fold
cross-validation. The first run was honest but modest: training accuracy reached 1.00
while test accuracy was only about 0.68 (F1 ≈ 0.66). That large gap between training and
test performance is the classic sign of a small, slightly imbalanced dataset — the model
had memorised its examples but generalised less well to unseen phrasing. The confusion
matrix made the cause concrete, showing that the under-represented intents were the ones
being mixed up. Rather than accept this, the training data for those intents was expanded
and rebalanced (to roughly 300 examples in total) and the model retrained. Test accuracy
then rose to about 0.75 and F1 to 0.74 — a clear, measurable improvement driven directly
by the diagnostic, which is exactly the iterative workflow the brief encourages.
Entity-level F1 remained the weaker area (~0.68), a known limitation of small-data entity
extraction with the DIET pipeline (Bunk et al., 2020) that is mitigated at runtime by the
form's free-text slot filling.

### 5.2 Dialogue testing

Conversation behaviour was checked with `rasa test core` against a set of test stories
covering the main journeys plus the awkward cases: gibberish input, the two-stage
fallback, flight booking, an open-ended question and human handover. All test stories
passed, giving 100% action-level accuracy. This indicates that the story design, the
fallback logic and the escalation path behave as intended, even if real users will of
course be less predictable than scripted tests.

### 5.3 Wider evaluation

Beyond raw metrics, the system was judged against the dimensions the brief sets out.
*Recommendation quality* aligns with sustainability criteria because the weighted score
foregrounds carbon and certification, and the ranking visibly changes when the user's
priority changes — an approach consistent with sustainability-oriented recommender research
(Zhou et al., 2024; Banerjee et al., 2024a). *Technical robustness* is supported by the defensive design: when an
external API is unavailable the bot continues on verified local data rather than failing —
a property that proved its worth when one travel-data provider's free portal was withdrawn
during development. On *privacy*, the in-memory tracker store keeps no personal data,
consistent with GDPR. On *environmental ethics*, every figure is labelled with its source
and only recognised certifications are used, directly countering the greenwashing risk
identified by Onur et al. (2026). *Inclusivity and UI/UX* are addressed through plain
language, screen-reader-friendly markup and quick-reply buttons that lower cognitive load,
reflecting evidence that the way sustainability information is presented shapes whether
users act on it (Banerjee et al., 2024b).

### 5.4 Limitations

The evaluation is necessarily limited. NLU accuracy, while improved, reflects a small
training set; the carbon figures are approximate; and no formal user study was conducted,
so claims about persuasiveness rest on design reasoning rather than measured behaviour
change — and the literature is clear that the intention–behaviour gap is real (Ni et al.,
2025). These are sensible candidates for future work.

---

## Chapter 6 — Deployment
*(≈200 words)*

The system was prepared for a reproducible deployment rather than left as a developer-only
prototype, in keeping with the view that Rasa remains a practical, deployable basis for
real conversational systems (Rodrigues and Fonseca, 2025). The action server is
containerised with Docker, and a Docker Compose file brings up the three moving parts
together — the Rasa server on port 5005, the action server on 5055 (kept on the internal
network so it is never exposed publicly) and the web front end. Configuration is handled
through environment variables: API keys for Climatiq, Travelpayouts and the LLM live in a
local `.env` file that is excluded from version control via `.gitignore`, so no secret is
ever committed. For hosting, HuggingFace Spaces using the Docker SDK was selected as the
practical, zero-cost option, sufficient for a demonstration of this kind; the same
container would run equally on AWS, Azure or GCP. A README documents the full clone-to-run
process step by step, and Pyngrok can be used for secure tunnelling during local testing.
This defensive, self-contained packaging directly answers the reliability and dependency
concerns repeatedly raised in reviews of conversational AI systems (Alharbi et al., 2025).
The complete, well-commented codebase — Rasa configuration, custom actions, frontend, tests
and documentation — is published to a public GitHub repository, with the link included in
this submission so the project can be inspected and reproduced; only a `.env.example`
template is shared, never the real keys.

## Conclusion
*(≈200 words)*

This project set out to design, build and evaluate Wander Leaf, an advanced conversational
agent that helps travellers plan more sustainable trips — a goal justified by tourism's
sizeable and growing carbon footprint (Lenzen et al., 2018). All of its objectives were
met. A working Rasa system was implemented with adaptive multi-turn intake, real-time
carbon estimation, live flight and hotel data, a weighted recommendation engine, a grounded
LLM advisor and a two-stage fallback leading to human handover. The evaluation showed
competent NLU performance that improved measurably through an evidence-led iteration,
alongside fully passing dialogue tests. More importantly, the design responds to the gaps
identified in the literature: it makes sustainability something the user can see and compare
at the moment of choice (Banerjee et al., 2024b; Ni et al., 2025); it keeps its
LLM grounded rather than free-generating, following evidence that this is where reliability
lies (Xie et al., 2024; Singh et al., 2024); and it guards against greenwashing through
source-labelled, certification-backed information (Onur et al., 2026). Its limitations —
modest NLU accuracy on a small dataset, approximate carbon figures and the absence of a
formal user study — point to clear future work: richer training data, route-level emissions
modelling and usability testing with real travellers (Ni et al., 2025). Overall, Wander Leaf
shows that honest, grounded design can make responsible travel choices easier to reach.

---

## List of References (working — complete the ‹AUTHOR› entries)

Alharbi, A., Pandit, A., Wilk, V., Rosenberger, P.J. and Miah, S. (2025) 'Artificial intelligence-enabled conversational agents in tourism and hospitality: a systematic literature review and future research directions', *Asia Pacific Journal of Tourism Research*. Available at: https://www.tandfonline.com/doi/full/10.1080/10941665.2025.2555204

Banerjee, A., Satish, A. and Wörndl, W. (2024a) 'Enhancing Tourism Recommender Systems for Sustainable City Trips Using Retrieval-Augmented Generation', *arXiv* preprint arXiv:2409.18003. Available at: https://arxiv.org/abs/2409.18003

Banerjee, A., Mahmudov, T. and Wörndl, W. (2024b) 'A User Interface Study on Sustainable City Trip Recommendations', *arXiv* preprint arXiv:2405.11243. Available at: https://arxiv.org/abs/2405.11243

Bunk, T., Varshneya, D., Vlasov, V. and Nichol, A. (2020) 'DIET: Lightweight Language Understanding for Dialogue Systems', *arXiv* preprint arXiv:2004.09936. Available at: https://arxiv.org/abs/2004.09936

Lenzen, M., Sun, Y.-Y., Faturay, F., Ting, Y.-P., Geschke, A. and Malik, A. (2018) 'The carbon footprint of global tourism', *Nature Climate Change*, 8(6), pp. 522–528. Available at: https://www.nature.com/articles/s41558-018-0141-x

Mo, B., Xu, H., Ma, R., Cho, J.-H., Zhuang, D., Guo, X. and Zhao, J. (2023) 'Large Language Models for Travel Behavior Prediction', *arXiv* preprint arXiv:2312.00819. Available at: https://arxiv.org/abs/2312.00819

Ni, X., Wang, D., Chang, J. and Li, H. (2025) 'Digital nudging for sustainable tourist behavior in new media', *Tourism Management*, 107, 105087. Available at: https://www.sciencedirect.com/science/article/abs/pii/S0261517724002061

Prasanna, A., Pushparaj, P. and Kushwaha, B. (2025) 'Conversational AI in Tourism: a systematic literature review using the TCM and ADO framework', *Journal of Hospitality and Tourism Management*. Available at: https://www.sciencedirect.com/science/article/abs/pii/S1447677025000865

Rodrigues, F. and Fonseca, J. (2025) 'Chatbot for student service based on the RASA framework', *Knowledge and Information Systems*. Available at: https://link.springer.com/article/10.1007/s10115-025-02655-4

Singh, H., Verma, N., Wang, Y., Bharadwaj, M., Fashandi, H., Ferreira, K. and Lee, C. (2024) 'Personal Large Language Model Agents: A Case Study on Tailored Travel Planning', in *Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing: Industry Track*. Miami: Association for Computational Linguistics, pp. 486–514. Available at: https://aclanthology.org/2024.emnlp-industry.37/

Xie, J., Zhang, K., Chen, J., Zhu, T., Lou, R., Tian, Y., Xiao, Y. and Su, Y. (2024) 'TravelPlanner: A Benchmark for Real-World Planning with Language Agents', *Proceedings of the 41st International Conference on Machine Learning (ICML)*. Available at: https://arxiv.org/abs/2402.01622

Zhou, X., Zhang, L., Zhang, H., Zhang, Y., Zhang, X., Zhang, J. and Shen, Z. (2024) 'Advancing Sustainability via Recommender Systems: A Survey', *arXiv* preprint arXiv:2411.07658. Available at: https://arxiv.org/abs/2411.07658

Aransyah, M.F., Hermanto, B., Muftiadi, A. and Oktadiana, H. (2026) 'Conversational AI in hospitality and tourism: a bibliometric–systematic review', *Cogent Business & Management*, 13(1), 2613599. Available at: https://www.tandfonline.com/doi/full/10.1080/23311975.2026.2613599

Chen, Y. (2025) 'Exploring customer intention of chatbot in tourism and hospitality sectors: a systematic review and way forward', *Tourism Recreation Research*. Available at: https://www.tandfonline.com/doi/full/10.1080/02508281.2025.2486314

Solano-Barliza, A., Arregocés-Julio, I., Aarón-Gonzalvez, M., Zamora-Musa, R., De-La-Hoz-Franco, E., Escorcia-Gutierrez, J. and Acosta-Coll, M. (2024) 'Recommender systems applied to the tourism industry: a literature review', *Cogent Business & Management*, 11(1), 2367088. Available at: https://www.tandfonline.com/doi/full/10.1080/23311975.2024.2367088

‹AUTHOR› (2025) 'Examining Digital Nudges to Influence Pro-Environmental Behavior', *Journal of Computer Information Systems*. Available at: https://www.tandfonline.com/doi/abs/10.1080/08874417.2025.2526385  ← ONLY remaining: open this link and add the author surname(s).

Onur, M., Soylu, A.G., Yorgancı, B. and Kılıçhan, R. (2026) 'A Systematic and Thematic Review of Greenwashing in the Tourism and Hospitality Industry', *Sustainability*, 18(3), 1255. Available at: https://www.mdpi.com/2071-1050/18/3/1255

---

*(Next: Introduction, then Chapters 2–6 and Conclusion, each to the word budget above.)*
