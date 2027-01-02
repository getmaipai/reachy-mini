---
title: "Automatic language detection and switching"
type: reference
audience: developer
---

This design separates language recognition from reply authorization and defines a default return rule.

## 1. Stock behavior and unknowns

The evidence below comes from the local stock app snapshot documented in [the experience map](experience-map.md#languages) and [the stock conversation guide](../../dev/stock-robot/conversation.md#language). The design does not assume access to the robot or its hosted backend.

| Question | What is verified | What remains unknown |
|---|---|---|
| Is there automatic language detection on the robot? | No. The robot streams audio to a hosted speech-to-speech service. Its local Silero model detects speech activity, not language. | How the hosted service selects a recognition or speech language in auto. |
| What does auto mean? | The setting is auto or a two-letter language code. With auto, the default personality answers in English unless explicitly asked to switch; personalities say to switch back when asked. | Whether the remote service independently detects language, how it handles code-switching, and its confidence or noise policy. |
| Which languages are offered? | English, French, Spanish, German, Italian, Portuguese, Russian, Chinese, Japanese, and Korean. Stock code comments name Qwen3-ASR for recognition and Qwen3-TTS for speech. | Actual language and dialect quality in the deployed service, and whether every voice works for every language. |
| What happens when a person changes the setting? | language.set saves the value and restarts the session. The old conversation history is lost and a greeting is requested again. | Whether future stock versions keep history or switch without reconnecting. |
| Does stock change language from ordinary conversation? | No local setting change. The model may follow a direct request because of the prompt. | Whether this is consistent across personalities and languages in practice. |
| What are the voice rules? | Nine named fixed voices belong to a personality. No language-to-voice map is present. | Per-language voice coverage, quality, and automatic voice selection in the remote service. |

**Conclusion:** we cannot reproduce a hidden stock detector because its auto behavior is remote and undocumented. We can design a better observable contract: detect at the brain or speech service, gate decisions with body-side policy, and keep the configured default separate from a temporary conversational language.

## 2. Behavior in one page

The default language is the fallback and the response language when evidence is unclear. A temporary language is attached to the active speaker when known, otherwise to the current conversation. It is a session choice, not a rewrite of the saved default. The robot follows a clear language request immediately if that language is in the Speak set and a compatible voice exists. In other turns, it changes only when the speech was conversational, long enough, and language evidence is strong. A brief ambiguous turn keeps the current language.

| Situation | Example behavior |
|---|---|
| Real Spanish sentence | Default is English. Visitor says, “¿Puedes ayudarme a encontrar la estación?” A speech recognizer and transcript both indicate Spanish with strong confidence. With Spanish in the Speak set, the robot replies in Spanish and displays “Speaking Spanish.” With Speak set to English only, it understands and replies in English (section 2). |
| A single “ow” | Default is English. The owner says “ow,” while an ASR language guess says Japanese. The utterance is too short and the transcript is an interjection, so it does not switch languages. The robot responds in English if it responds at all. |
| Visitor speaks French for three turns | The first substantial French turn is strong enough to switch. The next two French turns retain the temporary language. After a conversation pause, the session returns to English. If a different speaker is identified, their language evidence is evaluated separately. |
| Owner switches back | Owner says, “Back to English.” This explicit instruction immediately sets the active language to English, without changing the saved default or restarting the conversation. |
| Japanese song on the TV | The audio may contain Japanese speech, but the source is media or its language evidence is intermittent and lacks a conversational turn. It cannot set or refresh the conversation language. If source classification is unavailable, conversational policy still requires repeated speech turns, not one detected phrase. |
| Bilingual household | Each known speaker can have a temporary active language. A speaker's own latest clear utterance selects the reply language. A shared-room default remains the fallback for unknown speakers. Casual code-switching within a sentence is answered in the dominant language of the turn, while names and short borrowed phrases do not flip it. |

The robot must not announce a language change unless the dashboard status is visible or the person asks. It should just answer naturally. During a sustained mixed-language turn, preserve the dominant language or follow the explicit requested language; do not alternate voices sentence by sentence.

## 3. Decision logic

### Inputs and rule

Score only languages in the Understand set: the recognizer's languages when Understand is auto, the chosen list otherwise. The Speak set and installed voices apply afterward, to the reply language only (section 2). Keep separate sources of evidence rather than trusting a single model's top label.

Inputs per completed utterance:

- Audio language scores from ASR or a spoken language identification (LID) model, plus speech probability and voiced duration from VAD.
- Transcript text, detected language and confidence from a transcript language classifier.
- Utterance duration, token/word count, punctuation or sentence completeness, and whether it is a known interjection, backchannel, proper name, number, or likely ASR fragment.
- Speaker ID and its confidence when the Home speaker system supplies one. Speaker IDs are session-scoped unless explicitly linked to a saved person.
- Recent accepted turns and the current temporary language, with a timestamp per speaker.
- Configured default language, the Understand and Speak settings, the recognizer's supported languages, explicit user override, and whether the utterance is likely playback if a future source classifier is present.

Normalize each available signal to 0..1 confidence after calibration on fixtures. For each language L in the allowed set:

**score(L) = 0.50 × audio_lid(L) + 0.35 × transcript_lid(L) + 0.15 × turn_context(L)**

Renormalize weights across available signals. turn_context is 1 when the preceding accepted turn from this speaker used L, 0.5 when it is the conversation's temporary language, and 0 otherwise. Context may preserve a choice, but cannot start a language change by itself. If a signal is absent, drop its weight; if audio and transcript disagree by over 0.35, mark the turn ambiguous and do not switch.

### Starting values

These are design defaults for fixture tuning, not published model performance claims.

| Rule | Initial value | Effect |
|---|---:|---|
| VAD speech minimum | 0.70 speech probability for 250 ms voiced audio | Discard cough, click, knock, and sub-phrase noise before language logic. A selected brain may supply its own calibrated VAD event. |
| Minimum candidate utterance | 1.2 s and 3 lexical words, or a complete sentence with 2 words | Short utterances do not create an automatic switch. An explicit command bypasses this rule. |
| Automatic turn acceptance | Best score at least 0.78, margin over runner-up at least 0.18, audio/transcript agreement within 0.35 | Treat one substantial turn as conversational evidence. |
| Automatic switch | Two accepted candidate turns within 30 s, or one complete sentence of at least 7 words with score at least 0.90 | Limits one-turn mishears while keeping a clear long sentence responsive. |
| Hold after switch | Until one clear default-language turn | Keep answering in the temporary language during brief pauses. |
| Return to default | One clear default-language turn, or explicit “back to [language]” | Revert without resetting the conversation or greeting again. |
| Candidate expiry | 30 s | A single candidate turn cannot combine with unrelated later speech. |

Once switched, stay in the temporary language for accepted turns unless the person explicitly asks for another language or the return rule fires. A sustained code-switched turn uses the transcript's dominant language when it exceeds 65% of lexical tokens and passes the score gate. Otherwise keep the current language. Do not attempt per-word voice switching.

### Noise guard and overrides

Automatic switching is blocked for: less than 1.2 s, fewer than 3 lexical words, non-speech or low VAD probability, an incomplete ASR fragment, a one-word interjection (including “ow”), coughs and laughs, names alone, numbers alone, language score below threshold, a close tie, conflicting recognizers, or a turn identified as playback. Keep the current temporary language if one exists; otherwise use default. Never turn a language guess into a conversational response when the existing wake/addressee rules say not to answer.

Explicit commands take priority over statistical evidence. Match a small intent set in the transcript and, when available, the brain's intent parser: “speak Spanish,” “let's use French,” “back to English,” and “use my default.” Require a clear language name and normalize aliases such as “Mandarin” to a configured language. Apply the change to the current speaker, or the conversation if speaker identity is unavailable. If the requested language is unsupported or disallowed, stay in the current language and say briefly that it is unavailable. Explicit request to practice or translate is a task mode, not an automatic language preference update.

### How to tune

Build a versioned fixture set before choosing a production model. Include genuine speech across supported languages, short words and interjections, names, code-switching, varied accents, quiet speech, noise, coughs, TV/music, multiple speakers, and explicit overrides. Every audio clip has a label real, noise, or mixed, speaker label where safe, expected transcript/language, and a consent/licensing note. Transcript-only fixtures are usable in the first slice. Keep a separate development and holdout set. Report:

- False switches per hour of noise and media.
- Miss rate for real language changes, split by language and utterance length.
- Wrong-language reply rate and time to switch, from last audio frame to decision.
- Explicit override success rate and unsupported-language handling.

Tune the switch threshold against false switches first, then reduce missed real changes while holding the false-switch target. Initial acceptance goal: under 0.1 false switches per hour of noise/media in the labeled fixture mix, then owner review for real-room usability. That is a target, not a measured result.

## 4. Runtime by brain option

The robot's CM4 runs no language or speech generation model in the current design. Detection belongs with the brain or speech service, since audio already goes there and optional features must cost no memory when disabled. The host enforces language state and policy using compact values. Brain implementations advertise a language-detection capability; without that brain half, automatic switching is hidden and manual language controls remain.

| Brain | Detection and response-language control | Limits and evidence |
|---|---|---|
| Stock | Keep its hosted speech-to-speech path and documented prompt rule. A MaiPai host can expose default/allowed languages and explicit instructions if the service accepts dynamic turn instructions. | Hosted internals are not changeable by this repo. In the stock app language setting changes restart the session. Dynamic audio scores, mid-session TTS language selection, and hidden auto behavior are unknown. Do not claim automatic switching parity until the service exposes a contract. |
| Local Mini | Run STT and LID on the nearby computer. First investigate the selected tier's ASR auto-language output; candidate LID is Whisper or SpeechBrain VoxLingua107 ECAPA-TDNN; the merged bench decides. Send accepted transcript plus chosen-language instruction to the local model. | Stack defaults in the inspected docs/components.md are Moonshine Tiny English STT on p16/p32, Parakeet TDT v2 English on p64/p128, and Pocket TTS English. These are not multilingual switch-ready defaults. Stack reports model sizes and licenses in its generated component catalog; the exact tier selected must be checked before adding packages. |
| Own | Define a brain adapter contract that reports transcript, language scores, VAD, supported languages, and per-language voices. Prefer one multilingual ASR with auto-language plus the policy above; add a separate LID model only if fixture results improve. | Model, license, memory, speed and language support are owner-selected and must be reported by the adapter. No language decision runs on the CM4. |
| Home | Use the Home/Stack session. Home's sttSession.ts uses Silero VAD, speech buffering, transcript partials and Stack transcription; I found no language-switch policy in the inspected path. Home has language and voice metadata in its voice library and voice resolution code. Add per-turn language scores and a Home conversation policy before the body can enable this capability. | Home code is not itself proof of a shipped language detector. Stack default STT and TTS limitations apply until an alternative engine is selected. Keep any persistent language preference in Home, not on the robot. |

Candidate speech models and operational properties:

| Model | Use | Coverage and artifact | License and speed evidence |
|---|---|---|---|
| Whisper multilingual | ASR with language token detection; tiny, base, small, medium, and large variants | OpenAI implementation detects from up to the first 30 seconds. Weight files range from about 75 MB (tiny) to about 3 GB (large), depending on variant and precision. | MIT. No universal real-time speed claim applies across hardware. Use a short window plus VAD and measure on target computer. |
| SpeechBrain VoxLingua107 ECAPA-TDNN | Dedicated spoken LID, 107 language classes | Model card is 86.4 MB. Its paper reports 6.7% error on a manually verified 1,609-clip development set spanning 33 languages. This is not a short-word guarantee. | Apache-2.0 model card. No target-computer latency was published in the sources inspected. Benchmark clips from 0.5 to 5 seconds. |
| Excluded | MMS LID | Non-commercial weights, gigabyte scale. |
| Qwen3-ASR 0.6B / 1.7B | Multilingual ASR and language ID in one model | Official project reports 52 languages and dialects. Stock's hosted service names Qwen3-ASR, but not a model size. Weights vary with precision and quantization. | Apache-2.0. The technical report claims 92 ms average time to first token and 2,000 seconds transcribed per second at concurrency 128 for 0.6B. This is a server throughput result, not single-turn latency on our computer. |
| fastText or CLD3 on transcript | Cheap transcript language classification, not audio LID | Can corroborate long, correctly transcribed text; unreliable for a one-word transcript, names or borrowed words. Model artifact size depends on language model variant. | fastText library MIT, language ID model CC-BY-SA 3.0; CLD3 Apache-2.0. CPU inference is low cost, but transcript errors remain correlated with ASR. |

The initial version should use whichever multilingual ASR the selected brain already runs, with transcript classification as supporting evidence. Dedicated LID is a later measurable improvement, not an extra model loaded by default. No published benchmark establishes reliable language decisions on “ow,” names, or TV audio; only our fixture tests can answer that.

## 5. TTS and voice coverage

Language selection is valid only if a compatible TTS voice is ready. The brain adapter returns a per-language voice capability map. The current stock voice catalog has no verified language mapping. The inspected Stack defaults to Pocket TTS English on smaller profiles, Chatterbox Turbo on p64, and VoxCPM2 on p128; do not assume these are equally available on Linux or support ten languages.

| Engine/model | Languages relevant here | Size and license | Design status |
|---|---|---|---|
| Stack Pocket TTS English | English only in the current Stack catalog | 100M parameter model, about 0.20 GB weights, CC-BY-4.0; Stack measured 0.77 GB runtime on an Apple M4 Pro 24 GB | Stack does not publish a speed figure in components.md. Ready in Stack default profiles, but cannot satisfy other-language spoken replies by itself. |
| Kokoro-82M | Model family includes English, Spanish, French, Japanese, Chinese, Hindi, Italian, and Brazilian Portuguese voices; exact installed voice pack matters | 82M parameters, Apache-2.0 model | Candidate, not present as a Stack voice default in the inspected catalog. Prior-art notes report “8x real time” on a Pi 5 as a claim, not independently measured. Test each language/voice. |
| Piper | Many language-specific voice packs; available languages and voice quality depend on chosen voice | Per-voice ONNX model, commonly tens of MB; voice licenses vary and must be checked individually | Strong lightweight candidate where an acceptable licensed voice exists. No common speed figure applies across voices and hardware. Commons voice installer is for Piper extra voices; installed voice metadata must be used rather than guessing. |
| Qwen3-TTS | English, Chinese, Japanese, Korean, German, French, Russian, Portuguese, Spanish, Italian | 0.6B and 1.7B families; Apache-2.0 | Qwen project claims first audio packet latency as low as 97 ms; hardware and exact measurement conditions are not stated in the README. This is not a Reachy or Stack result. Requires a compatible runtime and target-tier memory/latency proof. |
| XTTS v2 | Multilingual speech in 17 languages, including most languages above | About 1.8B; Coqui Public Model License, non-commercial restrictions | Do not ship for a commercial product without legal clearance. Not the default recommendation. |
| Stack Chatterbox Turbo / VoxCPM2 | Actual language coverage needs voice-by-voice testing for selected Stack revisions | Stack component catalog lists pinned weights and Apache-2.0 for the cited MLX builds; artifact size varies | Do not promise language coverage from a family label alone. |

If a user explicitly chooses a language with no voice, do not silently speak the wrong language. Keep the text reply in the selected language on the dashboard, show “No voice is installed for Spanish,” and provide an action to select/install an eligible voice. If that interface is not available, say one short apology in the default language and continue only if the user agrees. Never repeatedly read the apology aloud. During automatic detection, the robot hears the language either way. It speaks the language only when it is in the Speak set and its voice exists; otherwise section 2 applies (one spoken line in the default language, the full reply as text).

All model sizes, licenses, languages and speeds are release-sensitive. Package only a pinned revision with recorded checksum and license. No speed number is inferred from parameter count; benchmarks must report hardware, quantization, warm/cold state, clip duration, real-time factor and first-audio latency.

## 6. Personality, prompt, and person memory

The language controller should set a structured per-turn field such as response_language=es, language_source=automatic|explicit|default, and language_confidence. The brain adapter translates that into the model's preferred mechanism: a turn-level control field if supported, otherwise a short instruction appended after personality rules. Do not rewrite or replace the personality prompt. The instruction must preserve existing length, warmth, safety, and tone rules. Language policy only answers “which language”; the personality continues to answer “how Reachy speaks.”

Recommended instruction, supplied as metadata when possible: “Reply in Spanish for this turn. Keep the active personality's usual short, warm style. Do not explain the language choice unless asked.” A persistent session-level default instruction states the configured default, while a temporary accepted language applies only to that turn sequence. Explicit “speak Spanish” changes the temporary language but not the household default unless the dashboard explicitly saves it.

Per-person language memory has exactly one proposed fact: preferred_language. Learn it only from repeated accepted use, not from a single inferred turn. Store in Home's person record with provenance, confidence, last-confirmed time and a clear delete/edit control; the remembered language is a person fact. It may seed that person's starting language when encountered, but one strong current utterance or explicit request wins. Do not store raw audio, transcripts, inferred ethnicity, nationality, or a language preference for an unknown speaker. In MaiPai Agent/Local without Home, keep language choices in volatile session state only.

This fits [people-and-sources-design.md](people-and-sources-design.md): Home owns person records and persistent person facts; Reachy receives only the minimum speaker/language hint needed for the current session. Its speaker identity and source classification are not proof that a language guess belongs to the owner.

## 7. Controls and visibility

Dashboard settings:

- **Default language:** auto (configured default selected separately) or a specific language. For this design, auto means detect with the policy above and fall back to the selected default.
- **Understand:** auto (any language the speech-in engine serves) or a chosen list. A list of only the default language loads no language identification model and imports nothing. Sections 2 and 3 has the fields and defaults.
- **Speak:** English only, English plus a chosen list, or all languages the voice engine can speak. Languages with no installed voice are dimmed out with the reason; never silently add one.
- **Temporary override:** language selector plus “Use default.” It applies immediately without session restart.
- **Status:** “Speaking Spanish” or “Default: English.” Show a confidence/decision reason only in a developer diagnostics view, never as user-facing certainty.

The host can render and enforce this policy, but a capability is exposed only when body support and the selected brain both implement it. Stock service limitations are clearly shown; the dashboard must not imply that its local toggle controls a remote backend that offers no dynamic-language interface.

## 8. Build and proof plan

Each slice is no more than one working day and has an offline proof. The first slice deliberately uses transcripts with a fake brain, no audio models and no robot.

| Slice | Files/area and half | Work | Offline proof |
|---|---|---|---|
| 1. Transcript policy | New transcript policy module and unit fixtures in host/ body; fake brain adapter contract in tests | Implement default/allowed languages, transcript confidence, noise guard, two-turn hysteresis, timeout, and explicit override. Use deterministic fixture transcripts. | Replay cases for real Spanish, “ow” misheard as Japanese, three French turns, return to default, mixed text, names, and unsupported override. Assert exact state transitions and false switches/miss rate. |
| 2. Audio evidence seam | host/maipai_body/ body adapter plus fake audio evidence provider | Extend brain event schema with VAD, transcript language, scores, duration, supported languages. Keep provider optional/off by default. | Replay JSON audio-score fixtures, disagreements and unavailable signals. Assert no import or memory cost when disabled. |
| 3. TTS capability map | Brain-specific voice catalog in host/ and commons proposal for reusable contract | Report per-language installed voices and license metadata. Add text-only fallback and dashboard status. | Fake installed/missing voice matrix; assert unsupported language never selects a wrong voice. Verify rendered controls against fixture capabilities. |
| 4. Home adapter | Home integration proposal, with any shared protocol defined in commons first; body consumes normalized session state | Have Home return language scores and voice map, implement the language policy at the brain boundary, and optionally link speaker language to Home's person fact. | Recorded, consent-cleared, locally stored fixtures; no Home network dependency in tests. Measure latency and error rates by language and speaker status. |
| 5. Local Mini/Own adapter | Brain adapter per option; common neutral contract proposed in commons | Add selectable multilingual ASR/LID/TTS only for selected tiers. Pin models and licenses. | Offline model fixture corpus on supported nearby computers, with cold-start memory, real-time factor, first-audio latency and quality scored. |
| 6. Stock capability check | Host body control and stock adapter only if a documented API exists | Determine whether hosted stock service accepts dynamic per-turn language instructions or scores. If not, show limitation and retain manual control. | Mock protocol test for advertised service capability and restart behavior. No robot access in this plan. |

Do not start with a detector download or robot experiment. Slice 1 proves that policy can reject single-word noise and return naturally before any model decision is introduced. A later robot trial requires separate authorization and must not be represented by offline results.

### Open questions for the owner

1. Answered 2026-12-11: Understand defaults to auto and Speak to English only, so hearing is open and speaking is opt-in (section 2).
2. Should automatic switching affect one speaker only when identity is known, or should it change the shared conversation language when identity is unknown?
3. Is a visible dashboard transcript/notice acceptable when the requested language has no installed voice, or should the robot ask for confirmation first?
4. Which languages should be enabled first, based on the owners' household and available licensed voices?
5. May Home save preferred_language after repeated use, or should that fact require explicit confirmation?

## 9. Research notes

Links below point to primary or official sources where available. “Read” means the source was inspected for this design. “Unverified” means the behavior is a proposal or a claim requiring local fixture/target-hardware confirmation.

| Topic | Status and finding | Source |
|---|---|---|
| Whisper language detection | **Read.** OpenAI's implementation detects language from up to the first 30 seconds when no language is specified. This is evidence that Whisper can provide a language token, not that a one-word turn is reliable. | [OpenAI Whisper implementation](https://github.com/openai/whisper/blob/main/whisper/transcribe.py), [Whisper paper](https://cdn.openai.com/papers/whisper.pdf) |
| SpeechBrain VoxLingua107 ECAPA | **Read.** Model card describes utterance language classification. Paper dataset has 1,609 manually verified evaluation utterances; short conversational fragments are not guaranteed. | [SpeechBrain model card](https://huggingface.co/speechbrain/lang-id-voxlingua107-ecapa), [VoxLingua107 paper](https://arxiv.org/abs/2011.12998) |
|  | **Read.** Meta's MMS project reports LID coverage across 4,017 languages. Broad coverage does not establish equal quality or short-utterance precision. | [Meta fairseq MMS README](https://github.com/facebookresearch/fairseq/tree/main/examples/mms), [MMS paper](https://jmlr.org/papers/v25/23-1318.html) |
| Qwen3-ASR | **Read.** Official project says language identification and ASR for 52 languages and dialects; size variants include 0.6B and 1.7B. Measure performance on our target tier. | [Qwen3-ASR project](https://github.com/QwenLM/Qwen3-ASR), [Transformers documentation](https://huggingface.co/docs/transformers/model_doc/qwen3_asr) |
| fastText and CLD3 | **Read for intended role; unverified for our transcripts.** Text LID can corroborate substantial transcript text. It cannot establish that short text or a name reflects the spoken language. | [fastText language identification](https://fasttext.cc/docs/en/language-identification.html), [Google CLD3](https://github.com/google/cld3) |
| the voice assistant multilingual behavior | **Read.** Amazon describes multilingual mode as supporting natural language changes in supported locales. The official docs do not establish thresholds suitable for Reachy. | the voice assistant multilingual mode announcement |
| Google Assistant bilingual behavior | **Unverified.** Current official help material found in this research pass did not provide a stable bilingual-mode policy or confidence rules applicable to this design. | No relied-on claim. |
| Siri language behavior | **Read.** Apple says some languages in India support mixed-language interaction; otherwise Siri language is a setting. This is limited locale support, not general automatic conversation switching. | [Apple Siri language support](https://support.apple.com/en-us/105012), [Change Siri voice or language](https://support.apple.com/en-us/120499) |
| ChatGPT Voice | **Read.** Official help says Voice should follow the latest part of the conversation, but overlap, background noise, network and microphone conditions affect recognition. It suggests selecting the most-used spoken language when detection is wrong. | [ChatGPT Voice help](https://help.openai.com/en/articles/8400625-voice-mode-faq) |
| Confidence thresholds and hysteresis | **Unverified as universal values.** The concrete numbers in section 3 are design starting points, to be tuned on labeled Reachy fixtures. | No published general threshold transfers across models, languages, and acoustic conditions. |
| Code-switching and short turns | **Read as a documented risk; exact failure rates unverified.** Prior Reachy builds found noise hallucination and misrecognition of names/short words. The detector must gate on duration and multiple evidence sources. | [Reachy prior-art lessons](prior-art/04-desktop-local-forks.md), [Lessons learned](lessons-learned.md#24-speech-and-language-models) |
| Kokoro | **Read.** 82M multilingual TTS family with Apache-2.0 model; exact voices and runtime package determine coverage. A Pi 5 8x-real-time claim appears in prior-art notes and is not independently measured here. | [Kokoro model card](https://huggingface.co/hexgrad/Kokoro-82M), [Reachy prior-art lesson](prior-art/05-jetson-and-gpu-builds.md) |
| Piper | **Read.** Many language-specific voice packs exist; each voice has its own model card/license. Check voice artifacts individually. | [Piper voice catalog](https://github.com/rhasspy/piper/blob/master/VOICES.md), [Piper project](https://github.com/rhasspy/piper) |
| Pocket TTS | **Read.** Kyutai describes a small 100M model; Stack currently ships an English model under CC-BY-4.0. Multilingual response coverage is not established for that Stack profile. | [Kyutai Pocket TTS](https://github.com/kyutai-labs/pocket-tts), [Stack component catalog](https://github.com/getmaipai/stack/blob/main/docs/components.md) |
| Qwen3-TTS | **Read.** Official project lists ten languages and 0.6B/1.7B model families under Apache-2.0 and claims first audio packet latency as low as 97 ms without stating hardware in that README claim. Local latency and voice quality remain unverified. | [Qwen3-TTS project](https://github.com/QwenLM/Qwen3-TTS), [technical report](https://arxiv.org/abs/2601.15621) |
| XTTS | **Read.** Multilingual voice model, but Coqui's model license includes restrictions incompatible with assuming commercial distribution rights. Legal review required before use. | [Coqui XTTS v2 model card](https://huggingface.co/coqui/XTTS-v2), [Coqui Public Model License](https://coqui.ai/cpml) |
| Home and Stack implementation | **Read locally.** Home sttSession.ts uses Silero VAD and transcription sessions. Stack's inspected catalog defaults STT/TTS to English profiles. Home voice catalog/resolve code has language metadata and matching but does not by itself implement auto-switch policy. | home/backend/src/lib/sttSession.ts, home/backend/src/lib/voiceLibrary.ts, home/backend/src/lib/voiceResolve.ts, stack/docs/components.md |
| Commons host implementation | **Partially read.** The pinned source checkout at commit b11e9d93b358e1304f2b4d48716c1a4c2da82160 was not present in the workspace. An older snapshot has an on-demand Piper extra-voice installer and broad dashboard translation catalogs, which do not establish speech language detection. Treat the pinned voice/install details as **unverified**. | host/pyproject.toml pin; available commons-tags snapshots |

## 2. Understand and Speak

Added 2026-12-11 on the owner's request. Understand and Speak are separate from the start: Understand controls recognition; Speak controls reply authorization. **Understand** is what the speech-to-text engine is asked to hear. **Speak** is what the robot may answer in. Detecting a language never grants permission to speak it. All language policy for Home lives in Home; Local Mini and Own implement policy in their selected brain adapters; Stock receives no MaiPai policy. Stack owns models and endpoints, the selected brain owns the policy, and the bot displays state and plays audio.

### The two settings

Shared-spec fields (`SPEC/`, commons first), set on the dashboard that Home settings, every bot and the chat voice page show. “English” below means the configured default language; if the owner changed that default, the labels use its name.

| Field | Values | Default | Notes |
|---|---|---|---|
| `understand_mode` | `auto`, `list` | `auto` | `auto` is every language the speech-in engine serves. |
| `understand_langs` | language codes | empty | Used with `list`. Always holds the default language; a list of one loads no language identification. |
| `speak_mode` | `default_only`, `default_plus`, `all` | `default_only` | Labels: English only, English plus a chosen list, all languages the voice engine can speak. |
| `speak_langs` | language codes | empty | Used with `default_plus`. The dashboard warns above three extra languages (HF19's old cap of two becomes a warning). |
| `heard_gloss` | on or off | off | See the gloss below. |
| person `speak_lang` | one code or none | none | On the person record in Home, next to `preferred_language`. |

The effective Speak set for a turn is the household set plus the identified person's `speak_lang`, minus any language with no installed voice. `speak_lang` is an owner decision made on the person record: it adds one language for that person only and does not widen the household. `preferred_language` stays a learned hint (section 6) that picks among allowed languages and never grants one.

### Pipeline for one turn

1. **Hear.** Home asks the Stack to transcribe with `language=auto`, or with the Understand list as the decoding set. Existing scoring (section 3) and hysteresis run on this heard language, over the Understand set only.
2. **Not understood.** If the language is outside the Understand list, or the engine does not serve it, the turn is not understood. The robot says once per conversation, in English, that it does not know that language; the dashboard feed names it. Home sends no model call.
3. **Choose the reply language.** The heard language is the reply language only if it is in the effective Speak set and a voice exists. An explicit “speak Spanish” is checked against the same set and cannot widen it.
4. **No permission.** Heard language not in the Speak set: reply in English. Nothing is announced; the robot just answers.
5. **No voice.** In the Speak set but no voice: one spoken line in English (“I understand German, but I have no German voice. The reply is on the dashboard.”), the full reply as text on the dashboard feed, once per conversation. Never read the text aloud in a wrong voice.
6. **Trace.** Each turn records `heard_language`, `response_language`, `language_source` and `reply_reason` (`allowed`, `not_in_speak_set`, `no_voice`, `not_understood`, `explicit_refused`). `reply_langs` in the daily plan's proof line is the sequence of `response_language`; the same line gains `heard_langs`, and each proof names its settings.

### Cases

Default is English. “Voice” means an installed voice for the heard language.

| # | Person speaks | Understand | Speak | What happens |
|---|---|---|---|---|
| 1 | French, full sentence | auto | English only | Understood. Answer in English. Dashboard shows “Hearing: French. Speaking: English.” |
| 2 | French, full sentence | auto | English plus French, voice | Answer in French after the section 3 switch rule; “speak French” switches at once. |
| 3 | German | auto | all, no German voice | One spoken English line that there is no German voice; German text reply on the dashboard. |
| 4 | Spanish | auto | all, voice | Answer in Spanish. |
| 5 | Korean | list: English, French | any | Not understood. One English line; the dashboard notes a language outside the list. No model call. |
| 6 | French | list: English, French | English only | Understood. Answer in English. |
| 7 | “Speak Spanish” | auto | English only | Refused: “I am set to speak English. The owner can add Spanish on the dashboard.” Later Spanish turns still get English replies. |
| 8 | “ow”, guessed Japanese | auto | all | Short-turn guard (section 3): no switch, English. |
| 9 | Spanish, from a household member, who has `speak_lang=es` | auto | English only | Spanish for a household member. A visitor speaking Spanish gets English. |
| 10 | Thai TV audio | auto | all | Not a conversational turn (section 3): no reply, no state change. |
| 11 | English with a French name | auto | English plus French | Dominant language wins: English. |
| 12 | Two known speakers, French and Spanish | auto | English plus French and Spanish, both voices | Each gets their own language; state is per speaker. |
| 13 | French, `heard_gloss` on | auto | English only | Answer in English, preceded by a short English gloss of what was understood. |
| 14 | French crisis phrase | auto | all | Safety path first. Use the reviewed line in French if one exists, else English (RK5). No gloss. |

### What it says it understood

Yes, as an option. The dashboard feed always shows the heard language and transcript for a non-default turn; that costs nothing. A spoken gloss (“You asked, in French, where the station is.”) is `heard_gloss`, off by default, spoken only when the heard language is not spoken back, one sentence, in English. It is a model call, so it adds a few hundred milliseconds (unmeasured). It is skipped on safety turns, for child and teen sessions, and for any turn Home marks `priority: safety`.

### How the older ideas relate

- **Hysteresis and `reply_langs`.** Hysteresis (section 3) tracks the heard language and is unchanged. The reply language is the output after the Speak check. Under English only, a French turn leaves hysteresis in French while the reply stays English, so a later Speak change takes effect on the next turn with no warm-up.
- **Allow-list (HF19).** The Speak set is the allow-list that guards against a wrong-language reply. The Understand setting only tunes decoding.
- **Stock `auto`.** Stock cannot split the two (see [the stock conversation guide](../../dev/stock-robot/conversation.md#language)). A language code forces hearing and speaking into that one language and adds a prompt line, and `auto` leaves recognition, reply language and voice to Pollen's hosted service. Stock can honor: one language for both (Understand list of one, Speak that language), and `auto` for both, with its behavior unknown. Stock cannot honor: Understand auto with Speak English only, an Understand list of several, or a Speak list. A prompt line telling `auto` to answer only in English is unproven, because the default prompt already says to switch only when told and the robot switched anyway. A new registry name `language_policy` (commons first) marks a brain that honors both settings; without it the shared page shows the single legacy language control, and the dashboard says that Stock cannot hear many languages and speak one.

### Capability map

Stack reports two lists (SM09, HF20): the languages the speech-in engine serves and, per language, the installed voices (`voice-capability-map`). Home merges them into `hello.ack{languages, voices}` and fills the dashboard from it. Understand offers every speech-in language. Speak offers only languages with a voice; the others are dimmed with “No voice installed” and, where a licensed voice exists, an install action. If a voice is removed later, that language drops out of the effective Speak set and the dashboard shows a notice.

### Requests and slices

Stack requests (SM10, SM09, SM12): `languages` (a list or `auto`) on `POST /v1/audio/transcriptions` as a decoding set, with `language`, `language_probability` and `allowed_mass` in the answer; the speech-in language list; a voice list per language. Parakeet v3 gives no label, so ECAPA fills in on the host (backlog SM10). Home owns the resolver, the pipeline, the fields, the dashboard and the person fact. A bot reads the fields from `hello.ack`, shows `language.state{heard, reply}`, plays what it is sent and declares `language_policy`. These slices fit between HS22 and HS25 of [the Home features page](home-platform-features.md).

| Slice | Half and work | Day | Machine proof |
|---|---|---|---|
| HV1 | Commons spec: the six fields, defaults, validation (the default language is always in both sets) | 1 | Schema test and fixture round-trip for all 14 cases |
| HV2 | Home: a pure resolver from heard language, settings, person and voice map to the reply and `reply_reason` | 1 | The case table as text tests, no audio |
| HV3 | Home: pipeline wiring for steps 1 to 6, with fake speech-in and fake voices | 1 | Replay of cases 1 to 8 and 13; asserts the spoken line's language and the feed text |
| HV4 | Stack: `languages`, `allowed_mass` and the two capability lists | 1 | Recorded clips (five each of English, French, Spanish, German, Korean): language returned, low `allowed_mass` for a clip outside the set |
| HV5 | Home: dashboard fields and dimming from the capability map | 1 | Rendered page against a fixture map: dimmed languages and reasons match |
| HV6 | Home: `speak_lang` on the person record and its owner edit | 1 | Case 9 and 12: one person's override widens only that person |
| HV7 | Bot, thin: read fields, show heard and reply, declare `language_policy`; Stock hides the split | 1 | Fake `hello.ack` with and without the capability; no import when off |
| HV8 | Home: `heard_gloss` and its skips | 1 | Cases 13 and 14: gloss spoken once, skipped on safety |

Nothing here has run on a robot or a hub. Hearing quality on short clips outside Indian languages is unmeasured (merged [language research](language-research.md)).
