# Literature Review — Wander Leaf: An Eco-Travel Advisor

> **How to finalise the citations (important):** Three sources are fully verified and
> already in correct Harvard form — Singh et al. (2024), Lenzen et al. (2018) and Bunk et
> al. (2020). For the remaining sources I have used a temporary in-text tag such as **[2]**
> that maps to the numbered reference list at the end. Open each link, use Google Scholar →
> "Cite" → Harvard to get the exact author surname(s) and year, then replace each tag (e.g.
> "[2]") with the proper Harvard form (e.g. "(Almeida et al., 2025)") in both the text and
> the reference list. Do not submit with the bracketed numbers still in place.
>
> *Approx. length: ~2,050 words (within the 3,000-word limit).*

---

## 2. Literature Review

### 2.1 Introduction to the review

The design of *Wander Leaf*, a conversational agent for sustainable tourism planning, sits
at the intersection of four research conversations: conversational artificial
intelligence (AI) in tourism, the natural-language-processing (NLP) and large-language-
model (LLM) techniques that power such systems, sustainability-aware recommendation and
interface design, and the behavioural and ethical questions that determine whether a
"green" travel tool genuinely changes behaviour. This review synthesises seventeen
sources across these themes, the majority published between 2023 and 2026, in order to
establish the state of the art, identify gaps the project addresses, and surface the
risks and limitations that shaped its design. The motivating premise is well evidenced:
tourism accounts for roughly 8% of global greenhouse-gas emissions and has been growing
faster than the wider economy, making the sector a meaningful target for behavioural
intervention (Lenzen et al., 2018).

### 2.2 Conversational AI and chatbots in tourism

Conversational AI has matured rapidly within tourism and hospitality, moving from scripted
FAQ bots toward context-aware assistants that support multiple stages of the traveller
journey. Recent systematic reviews converge on a consistent picture. A 2025 review
structured through the Theory–Context–Method and Antecedents–Decisions–Outcomes framework
reports that chatbots improve efficiency, availability and personalisation, but that
research remains fragmented and skewed toward adoption intention rather than design
quality [1]. A parallel systematic literature review of AI-enabled conversational agents
similarly emphasises personalisation and service efficiency while calling for deeper
attention to trust, transparency and the handling of complex, multi-turn requests [2]. A
2026 bibliometric–systematic review confirms the field's sharp growth and the recent
pivot toward generative AI and ChatGPT-style systems, noting rising scholarly interest in
accuracy, empathy and fairness [3]. On the demand side, a review of customer intention to
use tourism chatbots finds that perceived usefulness, ease of use and trust are the
dominant adoption drivers, but that users disengage quickly when a bot fails to understand
them or cannot escalate appropriately [4].

Two implications for *Wander Leaf* follow. First, the literature treats sustainability
largely as an add-on rather than a core conversational concern, leaving room for a system
that makes environmental impact a visible, comparable part of the dialogue. Second, the
recurring weaknesses — fragile understanding, weak escalation and limited transparency —
directly motivate the project's two-stage clarification fallback, explicit human-handover
mechanism, and source-labelled outputs.

### 2.3 NLP, large language models and the Rasa framework

The technical substrate of modern travel chatbots is shifting from intent-classification
pipelines toward LLM-based agents. Within the intent-based paradigm, the Dual Intent and
Entity Transformer (DIET) introduced a lightweight, plug-and-play architecture that jointly
performs intent classification and entity extraction and can combine sparse features with
pretrained embeddings, offering strong accuracy at low computational cost (Bunk et al.,
2020). This architecture underpins Wander Leaf's NLU layer and is well suited to
CPU-hosted deployment. Applied studies confirm DIET's practicality: a 2025 study built a
student-service chatbot on the Rasa framework and reported effective intent handling in a
real deployment [8], illustrating that Rasa remains a credible, reproducible basis for
academic conversational systems.

In parallel, LLMs have reshaped expectations of what a travel assistant can do. The
TravelPlanner benchmark demonstrated that, despite their fluency, LLM agents struggle to
produce feasible, constraint-satisfying itineraries when acting alone [7], while research
on travel-behaviour prediction shows LLMs can reason about mobility choices when supplied
with structured context [6]. Most relevant to this project, Singh et al. (2024)
introduced TravelPlanner+ and showed that grounding an LLM agent in an explicit user model
markedly improved the relevance and suitability of plans, with users preferring personal
plans in up to 87.3% of test cases (Singh et al., 2024). The clear lesson across this
strand is that LLMs are most reliable when *grounded* — constrained by structured data,
tools and user context rather than left to free generation. Wander Leaf operationalises
this by pairing a deterministic Rasa core with an LLM advisor whose prompt is
retrieval-grounded in the current trip context and a verified eco-database, and by
delegating numerically precise tasks (carbon, prices) to specialist APIs.

### 2.4 Sustainability-aware recommendation, carbon and interface design

A focused body of recent work addresses exactly the problem Wander Leaf targets:
embedding sustainability into travel recommendation and its presentation. A 2024 survey of
sustainability-oriented recommender systems maps how environmental objectives can be
incorporated into ranking, but warns of trade-offs between accuracy, popularity and
ecological impact [10]. Applied research on sustainable city-trip recommenders shows the
value of integrating CO₂ emissions and seasonality into the scoring function, and explores
retrieval-augmented generation to ground recommendations in verifiable data rather than
model "hallucination" [9]. Crucially for the design of this project, a user-interface
study of sustainable city-trip recommendations found that *how* environmental information
is displayed materially affects whether users choose greener options [11], reinforcing the
case for colour-coded, comparative carbon presentation. A broader literature review of
tourism recommender systems situates these advances within the field's longstanding
concerns of accuracy, personalisation and cold-start handling [12].

These studies validate three of Wander Leaf's core design decisions: a weighted scoring
function that combines carbon impact, price and stated user preference; a colour-coded
results card and a side-by-side emissions comparison across transport modes that make
environmental cost legible at the point of decision; and the use of a curated, verified
dataset (augmented with live API data) rather than unconstrained generation, mirroring the
retrieval-grounded approach advocated in the recommender-systems literature [9].

### 2.5 Persuasive design and behaviour change

Providing information is necessary but not sufficient to change travel behaviour, because
tourism is a hedonic, emotionally driven activity. Research on digital nudging for
sustainable tourist behaviour argues that the framing and structuring of choices can shift
behaviour predictably, proposing layered, situational nudge designs for new-media contexts
[13]. However, the evidence is nuanced: a 2025 study examining digital nudges for
pro-environmental behaviour confirms that nudges can raise green intentions but that the
intention–behaviour gap remains substantial and that overly obtrusive nudges can provoke
reactance in leisure settings [14]. This directly informs Wander Leaf's restrained
persuasive strategy: low-carbon options are ranked first and framed transparently (an
advisory high-emission alert paired with an offset suggestion) rather than being forced,
and quick-reply buttons reduce cognitive load while preserving the user's freedom to
choose any option or city.

### 2.6 Ethics: greenwashing, transparency, privacy and inclusivity

The defining ethical risk for any sustainability tool is greenwashing — presenting options
as greener than they are. A 2026 systematic and thematic review of greenwashing in tourism
and hospitality finds that misleading environmental claims erode consumer trust and
undermine the wider market for genuinely sustainable products, and that transparency and
verifiable certification are the principal antidotes [15]. This evidence shaped several
safeguards in Wander Leaf: every environmental figure is labelled as approximate with its
source; eco-credentials are drawn only from recognised certification schemes (Green Key,
EU Ecolabel, Biosphere, Rainforest Alliance); and the system declines to assert claims it
cannot substantiate. Data privacy is addressed through an in-memory tracker store that
persists no personal data, consistent with GDPR data-minimisation principles, while
accessibility and inclusivity are supported through plain conversational language,
screen-reader-friendly markup and optional multi-language interaction — concerns that the
adoption literature links directly to user trust [2], [4].

### 2.7 Synthesis: gaps, opportunities and risks

Reading these literatures together reveals three gaps that define this project's
contribution. First, although chatbots and recommender systems are well studied
separately, sustainability is typically a passive filter rather than a *visible,
comparative* element of the conversation; Wander Leaf addresses this by foregrounding
colour-coded, side-by-side carbon information at the moment of choice [11], [13]. Second,
the LLM literature shows that ungrounded generation is unreliable for planning [7], while
the recommender literature shows that retrieval-grounded, data-backed approaches perform
better [9]; Wander Leaf therefore adopts a hybrid architecture in which a deterministic
Rasa core and verified data constrain an LLM advisor. Third, both the behavioural and
ethical literatures warn that transparency and honest framing matter as much as raw
capability [14], [15], which is reflected in the system's anti-greenwashing safeguards.

The principal risks identified are equally instructive. Over-reliance on a single external
API is a recognised fragility; this materialised during development when one travel-data
provider's free portal was scheduled for decommissioning, validating a defensive design
that degrades gracefully to verified local data. Modest NLU accuracy on small training
sets is a known limitation of the intent-based paradigm (Bunk et al., 2020), mitigated
here through data augmentation and a tuned fallback threshold. Finally, the fluency of LLM
advice can mask a lack of verification [7]; grounding the advisor and labelling sources
are the project's response. Collectively, the literature both justifies Wander Leaf's
feature set and frames the critical evaluation presented later in this report.

---

## References

*(Verified entries are in final Harvard form. For entries marked “[confirm authors]”,
replace the bracketed text with the exact author list from Google Scholar before
submission. List is alphabetical by first author once completed.)*

1. [confirm authors] (2025) 'Conversational AI in Tourism: a systematic literature review using the TCM and ADO framework', *Journal of Hospitality and Tourism Management*. Available at: https://www.sciencedirect.com/science/article/abs/pii/S1447677025000865

2. [confirm authors] (2025) 'Artificial intelligence-enabled conversational agents in tourism and hospitality: a systematic literature review and future research directions', *Asia Pacific Journal of Tourism Research*. Available at: https://www.tandfonline.com/doi/full/10.1080/10941665.2025.2555204

3. [confirm authors] (2026) 'Conversational AI in hospitality and tourism: a bibliometric–systematic review', *Cogent Business & Management*. Available at: https://www.tandfonline.com/doi/full/10.1080/23311975.2026.2613599

4. [confirm authors] (2025) 'Exploring customer intention of chatbot in tourism and hospitality sectors: a systematic review and way forward', *Tourism Recreation Research*. Available at: https://www.tandfonline.com/doi/full/10.1080/02508281.2025.2486314

5. Singh, H., Verma, N., Wang, Y., Bharadwaj, M., Fashandi, H., Ferreira, K. and Lee, C. (2024) 'Personal Large Language Model Agents: A Case Study on Tailored Travel Planning', in *Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing: Industry Track*. Miami: Association for Computational Linguistics, pp. 486–514. Available at: https://aclanthology.org/2024.emnlp-industry.37/

6. [confirm authors] (2023) 'Large Language Models for Travel Behavior Prediction', *arXiv* preprint arXiv:2312.00819. Available at: https://arxiv.org/abs/2312.00819

7. [confirm authors] (2024) 'TravelPlanner: A Benchmark for Real-World Planning with Language Agents', *arXiv* preprint arXiv:2402.01622. Available at: https://arxiv.org/abs/2402.01622

8. [confirm authors] (2025) 'Chatbot for student service based on the RASA framework', *Knowledge and Information Systems*. Available at: https://link.springer.com/article/10.1007/s10115-025-02655-4

9. [confirm authors] (2024) 'Enhancing Tourism Recommender Systems for Sustainable City Trips Using Retrieval-Augmented Generation', *arXiv* preprint arXiv:2409.18003. Available at: https://arxiv.org/abs/2409.18003

10. [confirm authors] (2024) 'Advancing Sustainability via Recommender Systems: A Survey', *arXiv* preprint arXiv:2411.07658. Available at: https://arxiv.org/abs/2411.07658

11. [confirm authors] (2024) 'A User Interface Study on Sustainable City Trip Recommendations', *arXiv* preprint arXiv:2405.11243. Available at: https://arxiv.org/abs/2405.11243

12. [confirm authors] (2024) 'Recommender systems applied to the tourism industry: a literature review', *Cogent Business & Management*. Available at: https://www.tandfonline.com/doi/full/10.1080/23311975.2024.2367088

13. [confirm authors] (2024) 'Digital nudging for sustainable tourist behavior in new media', *Tourism Management*. Available at: https://www.sciencedirect.com/science/article/abs/pii/S0261517724002061

14. [confirm authors] (2025) 'Examining Digital Nudges to Influence Pro-Environmental Behavior', *Journal of Computer Information Systems*. Available at: https://www.tandfonline.com/doi/abs/10.1080/08874417.2025.2526385

15. [confirm authors] (2026) 'A Systematic and Thematic Review of Greenwashing in the Tourism and Hospitality Industry', *Sustainability*, 18(3), 1255. Available at: https://www.mdpi.com/2071-1050/18/3/1255

16. Lenzen, M., Sun, Y.-Y., Faturay, F., Ting, Y.-P., Geschke, A. and Malik, A. (2018) 'The carbon footprint of global tourism', *Nature Climate Change*, 8(6), pp. 522–528. Available at: https://www.nature.com/articles/s41558-018-0141-x

17. Bunk, T., Varshneya, D., Vlasov, V. and Nichol, A. (2020) 'DIET: Lightweight Language Understanding for Dialogue Systems', *arXiv* preprint arXiv:2004.09936. Available at: https://arxiv.org/abs/2004.09936
