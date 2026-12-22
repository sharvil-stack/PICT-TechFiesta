# Your checklist
## Keys (backend `.env`) — see README Step 0
- [ ] `GROQ_API_KEY` (free, console.groq.com/keys). Edge TTS needs no key.
- [ ] `GEMINI_API_KEY` + `GEMINI_MODEL` (current model id from ai.google.dev) *or* `OPENAI_*` *or* `XAI_*`, then `LLM_PROVIDER=...`
- [ ] `SARVAM_API_KEY`, then `STT_PROVIDER=sarvam`, `TTS_PROVIDER=sarvam`
- [ ] `CORE_SERVICE_TOKEN` if `CORE_AUTH_MODE=service_token`; `AI_SERVICE_API_KEY` if you expose the service
## `# VERIFY` details (checked against docs on 18 Dec 2026, never run with real keys)
- [ ] Groq: chat model `llama-3.3-70b-versatile` and `whisper-large-v3-turbo` ids were correct on 18 Dec 2026; Groq has no Marathi/Hindi TTS, hence Edge TTS (voice names `mr-IN-AarohiNeural`, `hi-IN-SwaraNeural`, `en-IN-NeerjaNeural`: check they still exist)
- [ ] Sarvam STT: `POST /speech-to-text`, header `api-subscription-key`, fields `model` (saaras:v4), `mode`, `language_code` (`unknown` = auto?), response `transcript`/`language_code` (`app/voice/sarvam.py`)
- [ ] Sarvam TTS: `POST /text-to-speech`, fields `text, language_code, model (bulbul:v3), speaker (shubh), speech_sample_rate, output_audio_codec`, response `audios[0]` base64
- [ ] Gemini: function calling via `google-genai`; thinking tokens count against `LLM_MAX_OUTPUT_TOKENS` (raise it or set `GEMINI_THINKING_LEVEL`)
- [ ] OpenAI/xAI: `max_completion_tokens` and `temperature` accepted by your chosen model; xAI base URL
- [ ] faster-whisper compute settings; gTTS Marathi voice exists
## Models
- [ ] `models/*/metadata.json`: `created` = TODO_USER for all three; SKAB licence in `sensor_anomaly`; versions are file hashes (`unversioned-xxxx`)
- [ ] Attribute the Arnesano dataset (CC BY 4.0) wherever you present results
- [ ] Decide analog sectors per real zone (`models/*/feature_map.yaml`); a new zone returns `MODEL_NOT_READY` until you do
- [ ] Spike threshold (`config/ml_thresholds.yaml`) was not tuned on real sensors
## Language
- [ ] Native-speaker review of every Hindi and Marathi string in `app/i18n/reasons.yaml`, `messages.yaml`, `reports/templates.py`, `voice/normalize.py`
## For your teammate (confirm or change)
- [ ] All paths in `app/core/endpoints.py`, incl. added `swap-confirm`
- [ ] Reading fields (`soilMoisturePct, ecUsCm, ph, airTempC, humidityPct, rainMm, pressureHpa, windKmh, radiationWm2, soilTemp0to7C, soilTemp7to18C`), history events (`start, end, deliveredVolumeL`)
- [ ] 409/422 body with `reasonCodes`; START requires `confirmationToken`
- [ ] Core enforces farm ownership (in `service_token` mode this service trusts any caller with the API key)
