# Wander Leaf — Test Queries

A full manual test script covering every feature. Type each message in the chat
and confirm the **Expected result**. The 14 supported destinations are:
Lisbon, Copenhagen, Kyoto, Costa Rica, Barcelona, Amsterdam, Rome, Reykjavik,
Bangkok, Bali, Vienna, Vancouver, Stockholm, Cape Town.

> Tip: refresh the page before a fresh run so you start a clean conversation.

---

## 1. Greetings & small talk
| Query | Expected result |
|---|---|
| `hi` | Friendly greeting from Wander Leaf, asks where you'd like to go |
| `hello` | Greeting |
| `good morning` | Greeting |
| `thanks` | "You're welcome…" |
| `thank you so much` | Thanks response |
| `bye` | Goodbye message |
| `see you later` | Goodbye |

## 2. Bot challenge
| Query | Expected result |
|---|---|
| `are you a bot` | Explains it's an AI eco-travel advisor |
| `are you human` | Same bot-identity reply |
| `who are you` | Bot identity |

## 3. Trip planning — supported destinations (happy path)
| Query | Expected result |
|---|---|
| `I want to plan a sustainable trip` | Starts the intake form (asks destination) |
| `Bali` | "Great — let's plan a sustainable trip to Bali" → asks origin |
| `Barcelona` | Starts planning for Barcelona |
| `plan a trip to Lisbon` | Starts planning for Lisbon |
| `I want to go to Kyoto` | Starts planning for Kyoto |
| `Costa Rica` | Starts planning (multi-word destination) |
| `Cape Town` | Starts planning |

Complete a full form, e.g.: `Bali` → origin `Berlin` → dates `next month` →
budget tap **Mid-range** → sustainability tap **Very important**.
**Expected:** hotel carousel (swipeable cards with carbon bands + "Find a stay"),
transport options, local experiences, offset option, and a **live flight price**.

## 4. Typo / fuzzy destinations
| Query | Expected result |
|---|---|
| `barelona` | Recognised as Barcelona → starts planning |
| `kyto` | Recognised as Kyoto |
| `i want to barelona` | Recognised as Barcelona |
| `copenhgen` | Recognised as Copenhagen |

## 5. Unsupported destinations (polite decline)
| Query | Expected result |
|---|---|
| `Paris` | "Sorry — we only plan trips to these 14 destinations…" + buttons |
| `I want to go paris` | Same polite decline + 14 option buttons |
| `i want to malta` | Polite decline + buttons (NOT a human handover) |
| `plan a trip to Tokyo` | Polite decline (Tokyo not supported) |
| `Nepal` | Polite decline + buttons |
| `I want to go to Berlin` | Polite decline (Berlin is an origin, not a supported destination) |

## 6. Country instead of city (origin validation)
Start a trip (`Bali`), then at the **origin** step:
| Query | Expected result |
|---|---|
| `germany` | "'Germany' is a country — please enter a specific city…" |
| `canada` | Same city-not-country guidance |
| `india` | Same guidance |
| `Berlin` | Accepted, planning continues |
| `Delhi` | Accepted |

## 7. Travel-date validation
At the **dates** step (or any date answer):
| Query | Expected result |
|---|---|
| `next month` | Accepted |
| `12 August` | Accepted |
| `2026-08-15` | Accepted |
| `yesterday` | Rejected — "that date is in the past" / re-ask |
| `12 January 2020` | Rejected as past date |
| `banana` | Rejected — "couldn't read that as a date" |

## 8. Carbon footprint
| Query | Expected result |
|---|---|
| `what's the carbon footprint of flying to Tokyo` | Carbon card with kg CO₂e + source |
| `how much CO2 from London to Paris` | Carbon estimate |
| `compare emissions of train vs plane` | Carbon comparison bar chart |
| `calculate the carbon footprint` | Carbon estimate / asks detail |

## 9. Flight booking & live fares
| Query | Expected result |
|---|---|
| `book a flight` | Asks destination, then origin |
| `flights from Berlin to Lisbon` | Flight card with a **live €fare** + Book link |
| `book a flight from Delhi to Bangkok` | Live fare (popular route) |
| `i want to fly to Bali` | Asks origin, then shows fare |
| `book a flight from germany` | Asks for a city (country rejected) |

> If a card shows "Search fares" instead of a price, that route/date simply has
> no cached fare on the free API — try Berlin→Lisbon, Delhi→Bangkok, London→Barcelona.

## 10. Eco questions (LLM advisor)
| Query | Expected result |
|---|---|
| `is flying worse than taking the train` | Informative eco answer |
| `what is carbon offsetting` | Explanation |
| `how can I travel more sustainably` | Tips |
| `what makes a hotel sustainable` | Explanation |
| `other tourist attractions in amsterdam` | Advisor answers (does NOT restart planning) |
| `what should I do in Bali` | Advisor answers |

## 11. Human handover
| Query | Expected result |
|---|---|
| `I want to talk to a human` | Handover banner + context-shared message |
| `connect me to a travel advisor` | Handover |
| `this is too complex, I need an expert` | Handover |

## 12. Error recovery / fallback (two-stage)
| Query | Expected result |
|---|---|
| `asdfghjkl` | Stage 1: "Sorry, I didn't quite catch that…" |
| `qwerty zxcv` (again) | Stage 2: offers quick-reply options |
| (repeat gibberish again) | Stage 3: escalates to a human |

## 13. Out of scope
| Query | Expected result |
|---|---|
| `what's the weather like` | Politely redirects to travel topics |
| `tell me a joke` | Out-of-scope handling |
| `what's the stock price of Tesla` | Out-of-scope |

## 14. End-to-end scenarios (for the report)
1. **City break:** `hi` → `Barcelona` → `Berlin` → `next month` → Mid-range →
   Very important → review full recommendation + live fare.
2. **Eco-tour:** `Costa Rica` → `London` → `12 August` → Premium → Very important.
3. **Decline + recover:** `Paris` → tap `Bali` from buttons → complete planning.
4. **Country guard:** `Bali` → `germany` (rejected) → `Munich` (accepted) → finish.
5. **Handover:** start planning, then `I need to speak to a human`.
