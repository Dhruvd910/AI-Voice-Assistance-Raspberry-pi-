import os
import sys
import math
import base64
import io
import json
import queue
import signal
import atexit
import subprocess
import time
import tkinter as tk
import threading
import re
import ctypes
import socket
import traceback
import glob
import fnmatch
import difflib
import random
import collections
import itertools
import contextlib
from datetime import datetime
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat, ImageTk

import languages
import netcheck
import profiles
import device_login
import kg_content
import store
import httpx
# A leaf: what each student has told her about themselves.
import friend_memory
# A leaf: the RE-TELL verdict reads its report card with visuals.parse_report.
import visuals
# A leaf: the DNS cache and the log's timestamps, installed in main().
import net


# .env loading and the tunables it feeds live in config.py, which reads the
# file on import -- so this import has to come before any os.getenv below.
import config  # noqa: F401  (imported for the .env it loads)
# The listening settings moved to config.py, with the prose that explains
# each of them; imported back by name because they are only ever read.
from config import (BARGE_IN_NEAR_MISS, KG_BARGE_IN_ENABLED,
                    KG_WAKE_WORD_ENABLED, MIC_ENERGY_CEILING,
                    NAME_DEVANAGARI, NAME_LATIN, RE_SLEEP_PHRASE, is_sleep_request, RE_STOP_TAIL,
                    MIC_ENERGY_FLOOR, NAME_END,
                    BARGE_IN_DEBUG, BARGE_IN_ENABLED, BARGE_IN_LEAD_S,
                    BARGE_IN_MARGIN, BARGE_IN_MS, BARGE_IN_WARMUP_FRAMES,
                    CAPTURE_RATE, CONTINUATION_MAX_ROUNDS, CONTINUATION_WAIT_S,
                    HALLUCINATIONS, MEDIA_BARGE_IN_MARGIN, MIC_CHUNK,
                    MIC_DEVICE_INDEX, MIC_MAX_GAIN, MIC_TARGET_PEAK,
                    MIN_SPEECH_RMS, MIN_SPEECH_SEC, PAUSE_THRESHOLD_NORMAL,
                    PREFERRED_MIC_NAMES, RE_HALLUCINATION, RE_WAKE_WORD,
                    RE_WAKE_WORD_ASLEEP, STT_MODEL, STT_PROMPT_MAX_CHARS,
                    STT_SEED_PROMPT, VAD_AGGRESSIVENESS, VAD_ENABLED,
                    VAD_FRAME_BYTES, VAD_FRAME_MS, VAD_MIN_RMS,
                    VAD_PREROLL_MS, VAD_RATE, VAD_START_MS,
                    VAD_TAIL_MS, WAKE_COLD_AFTER_S, WAKE_LISTEN_TIMEOUT_S,
                    WAKE_PHRASE_LIMIT_S,
                    WAKE_SEED_PROMPT, WAKE_SEED_PROMPT_ASLEEP, WAKE_STT_MODEL)

# The screen. ui.py imports THIS module back, and that cycle is safe only
# because nothing in it touches assist.* at import time; see ui.py's header
# before changing either import.
# Shared state lives in state.py so that ui.py, the media player and the
# action tags can all reach it without importing each other. The names
# imported here are never reassigned, only mutated in place, which is what
# makes importing them BY NAME safe; everything that IS reassigned is
# reached as state.<name>. See state.py's header before moving one group
# into the other.
import state
from state import get_device_state, note_media_started, set_playing_state
# Talking to the screen from another thread. In uibridge rather than here so
# that media.py and the action tags can reach the UI without importing the
# assistant, which is what kept those seams two-way.
from uibridge import ui_call, ui_invoke
import game_bank
from holo import bridge as holo_bridge   # the trial 3D Explorer; see holo/README.md
# Music and video. media.py imports nothing of ours but state, config and
# uibridge, so it is a leaf: this import only goes one way.
from config import AUDIO_OUTPUT_DEVICE, MPV_AUDIO_DEVICE
from media import (MEDIA_STOPPED_ACKS, MEDIA_WAKE_PHRASE_S, MEDIA_WAKE_TIMEOUT_S,
                   RE_STOP_MEDIA_PHRASE, _die_with_parent, detect_play_media,
                   media_duck_volume, media_is_paused, media_restore_volume,
                   media_set_pause, search_first_video, start_media_playback,
                   stop_media_playback)
# What she can do on the device. actions.py reaches four names back through
# this module at call time; see its header for which and why.
from actions import (ACTION_DATA_PREFIX, CLOSED_FILE_ACKS, FILE_CANCEL_ACKS,
                     FILE_FOUND_ACKS, FILE_MISSING_ACKS, IMMEDIATE_ACTIONS,
                     MODEL3D_DONE_ACKS, engine_try,
                     OPENING_ACKS, RE_CLOSE_FILE_PHRASE, RE_CONFIRM_NO,
                     RE_CONFIRM_YES, action_failure_sentence, device_state_block,
                     clear_offers, execute_action, file_query_topic, find_files,
                     note_learning, offer_asked_for, offer_for_topic, open_file_action,
                     parse_action, set_offers,
                     phrase_action_result, student_profile_block,
                     textbook_block)
# Everything she is told to be, and every fixed line she says. A leaf: it
# imports nothing but re, so this only goes one way.
from prompts import (AGENTIC_ACTIONS, ASSISTANT_SCOPE, EMOTION_PERSONA,
                     LANGUAGE_INSTRUCTIONS, LANGUAGE_ASKED_NOTE, LLM_BUSY, LLM_UNREACHABLE,
                     MODE_INSTRUCTIONS, RETELL_ACKS, RETELL_EVALUATE_AFTER_S,
                     RETELL_EVALUATION_PROMPT, RETELL_FOLLOWUP_PROMPT,
                     RETELL_FOLLOWUP_WINDOW_S, RETELL_MIN_LISTEN_S, RETELL_NUDGES,
                     RETELL_NUDGE_AFTER_S, RETELL_PHRASE_LIMIT_S, RE_RETELL_FOLLOWUP,
                     RE_RETELL_MARK_NOW,
                     LOST_THREAD_LINES, SEARCH_NOTICES, SLEEP_ACKS, UNIVERSAL_SYSTEM_PROMPT,
                     CAMERA_CANT_SEE, CAMERA_FAILED, CAMERA_LIVE_NOTE, CAMERA_LOOK_NOTE,
                     CAMERA_MISSING, CAMERA_OFF_ACKS, CAMERA_ON_ACKS, LOOK_PROMPTS,
                     BOARD_CANT_READ, BOARD_CLEARED_ACKS, BOARD_CLOSE_ACKS,
                     BOARD_LOOK_LINES, BOARD_NOTE, BOARD_OPEN_ACKS, BOARD_UNDONE_ACKS)
# The camera: a leaf. ai_loop decides when to look; camera.py does the looking.
import camera
import watching
# The board, full screen to write on: a leaf in the same shape as the camera.
# ai_loop sends the page with the question; whiteboard.py draws it and reads it.
import geometry
import whiteboard
from config import BOARD_MAX_TOKENS, BOARD_REASONING, LLM_PROVIDER, REASONING_OFF
# The voice. audio.py reads two names back through this module at call time.
# The Kindergarten flow. kg.py reads a few names back through this module at
# call time; see its foot for which.
# Hearing. speech.py reads groq_key_order back through this module at call time.
from speech import (ClampedRecognizer, HeldMicrophone, VoiceListener,
                    calibrate_barge_in,
                    audio_seconds, calibrate_microphone, capture_continuation,
                    clamp_energy, detect_microphone_index, disable_mic_agc,
                    get_microphone_device, is_probably_speech, list_microphones,
                    listen_for_media_command, listen_for_wake_word, looks_hallucinated,
                    looks_unfinished, stt_prompt_size, transcribe, transcribe_either,
                    wake_word_match, is_repeated_hallucination, rejoin_absorbed_consonant,
                    clamp_stt_prompt, segment_logprob, RE_STOP_TALKING)
from kg import (KG_DOUBT_PAUSE_S, KG_DOUBT_PHRASE_S, KG_DOUBT_WAIT_S,
                kg_asking_stopped, kg_cancel_listen, kg_capture_utterance,
                kg_handle_doubt, kg_holds_microphone, kg_listen_waiting,
                kg_serve_listen)
from audio import (audio_player_worker, list_cartesia_voices, set_speaker_volume,
                   spoken_parts, unspoken_lines)
from config import (BYTES_PER_SEC, CARTESIA_API_KEY, CARTESIA_MODEL,
                    CARTESIA_SAMPLE_RATE, CARTESIA_SPEED, CARTESIA_VOICE_ID,
                    VOICE_IDS, cartesia_client)
from state import note_spoken



from state import (kg_ask_cancel, kg_ask_event,
                   _kg_listen_lock, _kg_listen_next, _kg_listen_valid_from, audio_queue,
                   caption_lock, caption_state, device_state_lock, kg_active,
                   kg_listen_requests, kg_listen_results, media_active, playback_active,
                   sleep_event, speaker_live, stop_playback_event, subprocess_lock,
                   wake_event)

from ui import HeadlessUI, TutorUI
# Suppress ONNX Runtime warnings
os.environ["ORT_LOGGING_LEVEL"] = "3"

import requests
import speech_recognition as sr
import pyaudio
import audioop
try:
    import webrtcvad
except ImportError:
    # Not fatal: VoiceListener says so once at startup and the old
    # energy-threshold path is used instead. `pip install webrtcvad-wheels`.
    webrtcvad = None
import shutil
from groq import Groq
from openai import OpenAI
from cartesia import Cartesia
from ddgs import DDGS

# 1. The Ears (Groq STT) & Brain (OpenRouter LLM)
#
# Groq: Speech-to-Text (Whisper) — free tier, fast
# Support multiple keys to increase transcription quota (each key has independent budget).
GROQ_STT_KEYS = [k.strip() for k in
                 (os.getenv("GROQ_STT_KEYS") or os.getenv("GROQ_API_KEYS") or os.getenv("GROQ_API_KEY", "")).split(",")
                 if k.strip()]
# Bounded, so a network that has gone away costs seconds rather than a minute of
# a student standing there. transcribe() retries once on its own.
STT_TIMEOUT = httpx.Timeout(15.0, connect=4.0)
groq_stt_clients = ([Groq(api_key=k, timeout=STT_TIMEOUT) for k in GROQ_STT_KEYS]
                    or [Groq(api_key="", timeout=STT_TIMEOUT)])
_groq_stt_cursor = itertools.count()
_groq_stt_lock = threading.Lock()

def groq_key_order():
    """Rotate through STT client pool."""
    if len(groq_stt_clients) == 1:
        return list(groq_stt_clients)
    with _groq_stt_lock:
        start = next(_groq_stt_cursor)
    n = len(groq_stt_clients)
    return [groq_stt_clients[(start + i) % n] for i in range(n)]

# OpenRouter: LLM — text-based language models with access to multiple providers
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
# The SDK's default timeout is ten minutes. With a dropped connection that was
# a reply that never came: logs/liza.log, 14:07:33, a question heard and then
# eighteen seconds of nothing until somebody tapped Exit. connect is the part a
# dead network fails; read bounds the gap between streamed chunks, and
# start_chat_stream retries a failed connection straight away.
LLM_TIMEOUT = httpx.Timeout(20.0, connect=4.0)
openrouter_client = OpenAI(
    api_key=OPENROUTER_API_KEY,
    base_url="https://openrouter.ai/api/v1",
    timeout=LLM_TIMEOUT,
)


# ==========================================
# Configuration & Setup
# ==========================================

# LLM model via OpenRouter. Full model list at https://openrouter.ai/models
# Default: openai/gpt-oss-120b (via Groq). Also controls how long the room stays
# silent before she starts talking; see start_chat_stream().
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.4"))
# off | low | medium | high. THINKING IS OFF BY DEFAULT, AND THAT IS A LATENCY
# DECISION. gemini-2.5-flash is a reasoning model, so left to itself it writes a
# private chain of thought before the first word of the answer -- and nothing
# downstream can start until it does: no sentence, so no Cartesia request, so no
# sound. Measured on this device, same prompt, three runs each, time to first
# token:
#
#   reasoning enabled=false   0.66s     <- default
#   reasoning max_tokens=0    0.79s
#   effort=low + exclude      1.02s
#   nothing sent at all       1.30s
#
# That is half a second of silence saved on every single turn, on questions a
# knowledgeable person answers without stopping to think. Set this to low/medium
# /high if she is ever asked something that genuinely needs working out.
LLM_REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT", "off")
# Sent with every reply request; see start_chat_stream(). "exclude" keeps the
# chain of thought out of delta.content when thinking IS on -- everything that
# arrives there is read aloud, so without it she recites her own thinking.
LLM_TUNING = ({"extra_body": {"reasoning": REASONING_OFF, **LLM_PROVIDER}}
              if LLM_REASONING_EFFORT == "off" else
              {"reasoning_effort": LLM_REASONING_EFFORT,
               "extra_body": {"reasoning": {"exclude": True}, **LLM_PROVIDER}})
# Longest single pause while waiting out a rate limit; see start_chat_stream().
LLM_RETRY_MAX_WAIT_S = float(os.getenv("LLM_RETRY_MAX_WAIT_S", "5.0"))
# Charged against the rate limit on every request whether it is used or not; see
# the note where it is spent in start_chat_stream().
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "500"))


def board_tuning():
    """LLM_TUNING for a turn about the page on the board: thinking ON, at
    BOARD_REASONING. Half a second of silence is the right price for an
    ordinary question and the wrong one for "solve this" -- the slips that
    thinking catches are exactly the ones in a worked sum. Its reasoning is
    excluded from the reply, which is read aloud."""
    if BOARD_REASONING in ("", "off", "none", "0", "false"):
        return LLM_TUNING
    return {"extra_body": {"reasoning": {"effort": BOARD_REASONING, "exclude": True},
                           **LLM_PROVIDER}}

# ALSA's "default" device does not resolve without a configured ~/.asoundrc, so
# playback is pointed at a specific card.
#
# dmix rather than plughw: plughw takes the card EXCLUSIVELY, so whichever of
# Liza's voice or the music player opens it second just fails ("Device or
# resource busy") and dies silently. dmix mixes instead, and the plug: wrapper
# is needed because dmix itself is stereo-only while the TTS stream is mono.
# The inner quotes are part of the device name -- ALSA misparses it without
# them. Check `aplay -L` if this needs to change.


# Wake word. Standby only transcribes when the mic actually hears speech, so a quiet
# room costs nothing, but a noisy one will spend Whisper calls. Set WAKE_WORD=0 to
# go back to tap-only waking.
WAKE_WORD_ENABLED = os.getenv("WAKE_WORD", "1") != "0"


# Used ONLY by the periodic check that listens OVER a playing track, where the
# thing being transcribed is almost always the track itself.
#
# Both other patterns are far too loose for that. Observed, from the soundtrack
# of a video the student had just asked for: "झाले लीज़ा कर दो प्यादेन",
# "लीज़ा लीज़ा लीज़ा लीज़ा।" and "हे लागा।" -- narration and music, transcribed
# by a Whisper primed with WAKE_SEED_PROMPT, all matching and all stopping the
# video within seconds of it opening. RE_WAKE_WORD_ASLEEP does not help: its
# Devanagari branch makes the greeting OPTIONAL, so a bare "लीज़ा" still matches.
#
# So here the greeting is required in BOTH branches, and the fuzzy consonant
# skeleton is gone. Video narration does not say "hey Liza"; a student does.
#
# The cost -- that a bare "Liza, stop" is ignored on this path -- is paid back
# by the level-margin path, which keeps the loose pattern precisely because
# clearing the bar is already proof a person spoke over the track.
# The one exception to "the greeting is required here". A bare name is unsafe
# over a track because songs say names; a bare name with STOP as the very next
# word is not, because songs do not tell Liza to close the video. This is what
# people actually say to something that is already playing -- "Liza, stop",
# "Liza band karo" -- and requiring "hey" in front of it is why they ended up
# saying it four times. RE_STOP_TAIL is shared with RE_WAKE_WORD, so the loose
# pattern the level-margin path uses accepts exactly the same commands.
RE_WAKE_WORD_OVER_MEDIA = re.compile(
    r'\b(?:hey|hi|hello|ok|okay|hay)\s+' + NAME_LATIN + r'\b'
    r'|(?:हे|अरे|ओके|हाय|सुनो|हैलो)\s*' + NAME_DEVANAGARI + NAME_END
    + r'|(?:\b' + NAME_LATIN + r'\b|' + NAME_DEVANAGARI + NAME_END + r')'
    + RE_STOP_TAIL,
    re.IGNORECASE)



# Music and video hold the microphone shut (a song's own lyrics come back as
# commands otherwise), which would leave "stop the music" as the one spoken
# request Liza could never hear. So while media plays she listens for the WAKE
# WORD only, on the strict from-sleep pattern -- lyrics do not say "Hey Liza".
MEDIA_BARGE_IN = os.getenv("MEDIA_BARGE_IN", "1") != "0"
# Gap between attempts. Each one is a paid STT call on a clip that is almost
# always just the track itself: the music is the loudest thing in the room, so
# it opens a phrase immediately every time and the full phrase limit is spent
# recording it. At the original 2s that came to roughly one Whisper call every
# eight seconds for the whole length of a song -- around twenty-five per track,
# all of them transcribing the song, and enough to run the account into rate
# limits that then break the STT the STUDENT is waiting on.
#
# 3.0 rather than the 6.0 this was set to, because the reasoning above only
# holds while this poll is the ONLY way in. It is not any more: MEDIA_BARGE_IN_
# MARGIN gives a voice raised over the track an instant path that costs nothing,
# so this is now the backstop for someone speaking quietly rather than the
# primary route, and 6s of it was most of the delay in "Hey Liza, stop the
# music". Still slow enough to keep the call count per track in the low tens.
#
# 5.0. It was raised to 10.0 on the grounds that this check dips the volume, and
# it does not: `ducked_volume` is only taken when a voice armed the level path,
# and the blind check listens OVER the track at full volume. So the only thing
# a longer gap bought was fewer Whisper calls, and the only thing it cost was
# the one case this check exists for -- somebody speaking too quietly to arm the
# level path, waiting up to ten seconds to be heard at all.
#
# Each check occupies MEDIA_WAKE_TIMEOUT_S plus the phrase it records, so at 5.0
# the cycle is seven to ten seconds: roughly twenty-five calls over a
# three-minute song, which is where this sat when the count was last thought
# acceptable. A voice at normal volume does not wait for any of this; it arms
# the level path and gets a retry 0.6s later.
MEDIA_BARGE_IN_COOLDOWN_S = float(os.getenv("MEDIA_BARGE_IN_COOLDOWN_S", "5.0"))
# And a much shorter one after a check that a VOICE triggered.
#
# The cooldown above is for the blind timer, which runs whether or not anybody
# is there. A check that fired because somebody spoke over the track is a
# different thing entirely: it is evidence that a person in the room is trying
# to say something, and the commonest reason it came back with nothing is that
# they were half a second into the sentence when the two-second window opened.
# Pushing the next chance five seconds out is what turns "Liza, stop" into
# saying it four times.
MEDIA_RETRY_COOLDOWN_S = float(os.getenv("MEDIA_RETRY_COOLDOWN_S", "0.6"))
# Whether a SUSPECTED voice turns the track down before the wake check (1), or the
# check listens over the track as it is (0, the default).
#
# Off since 2026-09-19. Reported: "even in a silent room, when music or a video
# plays, she turns the volume low and high by herself" -- in one session the first
# song was ducked six times with nobody talking, and every one of those checks
# transcribed near-silence ('Bye.', '.', 'Thank you.'). The level path arms on the
# track's own loud moments and on any small sound in the room, and each false arm
# was an audible dip. On this Pi the microphone hears the speaker only faintly
# (measured: quiet room ~200, the track adds ~400, a voice runs 280-1600), so
# Whisper picks a wake word out of the undimmed track well enough, and the only
# thing the duck still bought was a noticeable dip for nothing. A confirmed wake
# word still PAUSES the track below, so the command after it is heard in quiet.
MEDIA_DUCK_ON_SUSPICION = os.getenv("MEDIA_DUCK_ON_SUSPICION", "0") == "1"
# No wake-word check at all for this long after a player comes up.
#
# Observed, and reported as "it opens the file but after 1-2 seconds it closes
# automatically": the video starts, its own soundtrack is the first thing the
# barge-in reference ever measures, and the reference was seeded from a frame
# recorded before any audio was flowing. So the track instantly cleared a bar
# set against silence, a wake check ran on the video's own dialogue, and Whisper
# -- primed with WAKE_SEED_PROMPT, which is literally "Hey Liza. हे लीज़ा।" --
# handed that prompt straight back. Matched as a wake word, the video was
# stopped about a second after it opened, every time.
#
# Nobody asks Liza to stop something in the first moments of it, so waiting
# costs nothing real, and it gives the level reference time to settle against
# the actual track instead of against the silence before it.
#
# 4.0 rather than 8.0: what this guard is really waiting for is the level
# reference to stop being seeded from silence, and BARGE_IN_LEAD_S already
# covers that in under a second. The rest was margin bought before the seeding
# was understood, and it was paid for by being completely deaf for the first
# eight seconds of every track -- which is exactly when somebody who opened the
# wrong file wants to say so.
MEDIA_START_GRACE_S = float(os.getenv("MEDIA_START_GRACE_S", "4.0"))

# Weather panel. The key lives in .env so it never reaches the repo.
WEATHER_API_KEY = os.getenv("WEATHER_API_KEY", "")
WEATHER_CITY = os.getenv("WEATHER_CITY", "Delhi,IN")
WEATHER_REFRESH_S = int(os.getenv("WEATHER_REFRESH_S", "900"))

HISTORY_FILE = os.getenv("HISTORY_FILE", "chat_history.json")
MAX_HISTORY_TURNS = 6



# ---------- student profiles and the Kindergarten flow ----------
# Set while a KG student is on the device. ai_loop parks on this instead of
# listening: a pre-reader gets the spelling and story screens and nothing else,
# so the open microphone and the whole question-and-answer path stay shut. It is
# an Event rather than a bool because ai_loop waits on it, and .wait() with a
# timeout is what keeps that loop off the CPU while a child taps at letters.

# The KG screens run on the Tk thread; the microphone belongs to ai_loop, which
# opens it once and never lets go (see HeldMicrophone / VoiceListener -- this
# dongle wedges if a stream is re-opened per listen). So a KG screen cannot just
# listen for itself without standing up a second audio stack, which is the one
# thing the brief for this feature ruled out.
#
# Instead ai_loop, which is otherwise PARKED for the whole of KG mode, services
# listen requests from these two queues. The Tk side asks and then polls for the
# answer with root.after, so no Tk call is ever made off the Tk thread.

# A request and its answer used to be two unrelated queues, with the screen
# simply taking whatever turned up next. That held together only while every
# listen was short. It stopped holding the moment the spelling and counting
# screens were given the patience they actually need: ai_loop can now be inside
# one listen for the better part of a minute, so a child who taps Back and
# starts something else leaves a listen in flight, and the answer to it arrives
# long after the screen that asked has gone. The new screen then takes it, and
# ITS answer -- the one the child is sitting there waiting for -- is the one
# that gets dropped. That is the test sitting on "I'm listening..." forever.
#
# So every listen now carries an id, an answer carries the id of the request it
# belongs to, and a screen accepts only its own. Asking for a new listen
# abandons every older one, which also reaches INTO the listen ai_loop is
# blocked in and ends it early -- see the cancel argument to wait_for_utterance.



# ---------- device state (rule 7, the agentic actions) ----------
# What the device is actually DOING, as opposed to what it has been told. Handed
# to the model at the bottom of every system prompt by device_state_block(), so
# "stop the music" with nothing playing is answered with "there's nothing
# playing" instead of a confident stop of nothing.
#
# Locked because these are written from three different threads: ai_loop when it
# executes an action, the Tk thread when a button is tapped, and the media
# watcher when a song simply ends on its own.



ECHO_GUARD_SEC = 2.5      # treat mic input as suspect this long after speaking
MIC_SETTLE_SEC = 0.4      # let the speaker drain before opening the mic


# Echo detection scores how much of what the mic heard also appears in what Liza
# just said. Function words have to be excluded from that score: last_spoken_text
# is 600 characters of her recent speech, so nearly every English or Hindi
# stopword is somewhere in it, and an ordinary sentence like "it is in the leaf
# and it uses light" scores 5/8 on those alone and gets thrown away as echo.
# RE-TELL made that fatal rather than annoying -- a dropped chunk is a piece of
# the student's answer that never reaches the examiner, with nothing on screen
# or in the log to say a mark was based on half a recitation.
ECHO_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "am", "it", "its",
    "this", "that", "these", "those", "i", "you", "he", "she", "we", "they", "me",
    "my", "your", "and", "or", "but", "so", "if", "then", "than", "of", "in", "on",
    "at", "to", "for", "from", "with", "by", "as", "into", "about", "not", "no",
    "do", "does", "did", "can", "will", "would", "should", "have", "has", "had",
    "what", "which", "who", "how", "why", "when", "there", "here", "very", "also",
    "है", "हैं", "था", "थी", "थे", "हूँ", "हूं", "रहा", "रही", "रहे", "का", "के", "की",
    "को", "में", "से", "पर", "और", "या", "यह", "वह", "ये", "वे", "एक", "भी", "ही",
    "कि", "तो", "जो", "मैं", "आप", "तुम", "हम", "नहीं", "क्या", "कर", "करना", "लिए",
    "होता", "होती", "होते", "हुआ", "हुई", "गया", "गई", "दिया", "लिया", "बहुत",
    "सब", "कुछ", "अब", "फिर", "जब", "तब", "ठीक", "अच्छा", "जी",
}

# Devanagari vowel signs and the virama are combining marks, and Python's \w
# excludes those categories, so r'\w+' does not tokenise Hindi -- it shreds it
# into bare consonants. "मैंने प्रकाश संश्लेषण" comes apart into म, न, प, रक, श,
# स, षण, and those fragments collide with the fragments of any other Hindi
# sentence, which made every Hindi utterance look like an echo of the last one.
# Adding the Devanagari block back keeps each word in one piece. The two danda
# codepoints are carved out of that range: they are sentence punctuation, but
# they live inside the block, so including them leaves "बोलिए।" and "बोलिए" as
# two different words that never match.
RE_ECHO_TOKEN = re.compile(r'[\wऀ-ॣ०-ॿ]+')   # U+0964/5 = । ॥

def echo_words(text):
    return set(RE_ECHO_TOKEN.findall((text or "").lower()))


# How much of a KG answer has to be Liza's own words before it is thrown away,
# and how many words it must have before it is judged at all.
KG_ECHO_MIN_WORDS = 3
KG_ECHO_RATIO = 0.6


def sounds_like_her_own_prompt(text):
    """True when a KG answer is really Liza's own question coming back.

    The conversation path has guarded against her own voice since the echo work
    went in; the KG screens never did, and they are where it does the most
    damage. logs/liza.log has "How many do you see?" and "What is this?" arriving
    off the microphone and being marked as the child's answer to those very
    questions -- so the child is told they are wrong for something they never
    said.

    Only answers of three real words or more are judged, and single letters do
    not count as words. A KG answer is a word, a number, or a run of letters, and
    a short answer that appears in her prompt is the COMMON case rather than an
    echo: "cat" is exactly what a child says when she has just asked them to
    spell cat, and "C A T" must survive for the same reason.
    """
    heard = [w for w in RE_ECHO_TOKEN.findall((text or "").lower()) if len(w) > 1]
    if len(heard) < KG_ECHO_MIN_WORDS:
        return False
    hers = set(RE_ECHO_TOKEN.findall((state.last_spoken_text or "").lower()))
    if not hers:
        return False
    return sum(1 for word in heard if word in hers) / len(heard) >= KG_ECHO_RATIO

# How long a verbatim stretch of Liza's own words has to be before what the
# microphone heard is her voice rather than the student's. Four, chosen by
# scoring both rules over every utterance in logs/liza.log: 758 of her own
# sentences (including four real STT-mangled bleeds the KG guard caught) and 165
# accepted student utterances. Run>=4 catches 100% of hers and wrongly eats 3.6%
# of the student's; the ratio test it replaces caught 99.9% and ate 9.7%.
ECHO_RUN_WORDS = 4


def echo_run_length(heard, spoken):
    """The longest run of consecutive words from `heard` that appears verbatim
    in `spoken`.

    THIS IS THE TEST THAT SEPARATES ECHO FROM A FOLLOW-UP QUESTION, and a shared
    vocabulary is not. Speaker bleed is Liza's own sentence coming back, so it
    repeats her PHRASING; a student asking about what she just said reuses her
    TOPIC WORDS and nothing else. The ratio test could not tell those apart, and
    the second one is the more common event -- a child who has just been told
    about rainbows asks about रंग and सात, which is most of the content words in
    a short question. logs/liza.log has that exact sentence being thrown away as
    her own voice at a ratio of 0.44, twice, while she talked over the top.
    """
    h, sp = RE_ECHO_TOKEN.findall((heard or "").lower()), \
            RE_ECHO_TOKEN.findall((spoken or "").lower())
    if not h or not sp:
        return 0
    best = 0
    for i in range(len(h)):
        # Only ever asks about runs LONGER than the best so far, and stops the
        # moment one fails: a run that is not present cannot have a longer one
        # starting at the same word.
        for j in range(i + best + 1, len(h) + 1):
            run = h[i:j]
            if any(sp[k:k + len(run)] == run for k in range(len(sp) - len(run) + 1)):
                best = len(run)
            else:
                break
    return best


def sounds_like_echo(heard, spoken):
    """True when what the microphone heard is Liza's own voice coming back."""
    run = echo_run_length(heard, spoken)
    if run >= ECHO_RUN_WORDS:
        return True
    # A SHORT utterance that is entirely hers is echo however short the run --
    # "नमस्ते!" bleeding back is two words and cannot reach four.
    words = RE_ECHO_TOKEN.findall((heard or "").lower())
    return bool(words) and run == len(words) >= 2


def echo_overlap_ratio(heard_words, spoken_words):
    """How much of `heard_words` looks like Liza's own voice coming back.

    Scored on content words. Falls back to the raw sets only when the student's
    utterance is nothing BUT stopwords, which is exactly what a short
    acknowledgement ("go on", "ठीक है") sounds like bleeding back in."""
    heard_content = heard_words - ECHO_STOPWORDS
    if not heard_content:
        return len(heard_words & spoken_words) / len(heard_words) if heard_words else 0.0

    matched = heard_content & (spoken_words - ECHO_STOPWORDS)
    # One or two content words cannot be scored by ratio -- the answer can only
    # be 0, 0.5 or 1, and a single coincidental word already clears any sane
    # threshold. "So what I have learned is that the plant..." carries just
    # {learned, plant}, and "learned" appears in the RE-TELL intro, so a ratio
    # test drops the student's opening sentence every time. Below three content
    # words, demand that ALL of them match before calling it echo.
    if len(heard_content) < 3:
        return 1.0 if len(matched) == len(heard_content) else 0.0
    return len(matched) / len(heard_content)


def kill_stray_media():
    """Kills media players left behind by a previous run that was killed
    outright. Matched on our own audio-device string so it cannot take out an
    unrelated mpv the user started themselves."""
    try:
        out = subprocess.run(["pgrep", "-af", "mpv"], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return
    for line in out.splitlines():
        pid, _, cmd = line.partition(" ")
        if MPV_AUDIO_DEVICE in cmd and pid.isdigit():
            try:
                os.kill(int(pid), signal.SIGKILL)
                print(f"[MEDIA] Killed stray player from a previous run (pid {pid}).", flush=True)
            except Exception:
                pass
HEADLESS_MODE = False


# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------


PAUSE_THRESHOLD_RETELL = float(os.getenv("PAUSE_THRESHOLD_RETELL", "1.6"))



# Same trade as WAKE_LISTEN_TIMEOUT_S: a longer wait for speech to begin returns
# just as fast when it does, and halves how often the capture device is cycled
# during an active session.
IDLE_LISTEN_TIMEOUT_S = 10
# ~2 minutes of quiet before standby. It was 30s, which dropped a student who had
# stopped to think. Longer also means more of the room's own talk gets answered.
STANDBY_AFTER_TIMEOUTS = 12


RE_ANSWER_PREFIX = re.compile(r'ANSWER:\s*')
RE_GREETING_PREFIX = re.compile(r'^\s*(?:"|\')?\s*(hi there|hello there|hi|hello|hey|greetings)\b\s*[,!.:-]+\s*', re.IGNORECASE)
RE_EMOJI = re.compile(r'[\U00010000-\U0010ffff]')
# " * " and " x " between two things, and the real multiplication sign. Bounded
# by whitespace on both sides so markdown emphasis and ordinary words are safe.
RE_TIMES_SIGN = re.compile(r'(?<=\s)[*\u00d7\u2715\u2716](?=\s)')
RE_SENTENCE_SPLIT = re.compile(r'(?<=[.?!।])\s+')
RE_DEVANAGARI = re.compile(r'[ऀ-ॿ]')
RE_LATIN_WORD = re.compile(r'[A-Za-z]{2,}')
# Whisper regularly hears Hindi as Urdu (same spoken language, different script) and
# writes it in Arabic script, which neither voice can read. Same for the other Indic
# scripts it falls back to. Detecting these lets us re-read the audio as Hindi.
RE_UNREADABLE_SCRIPT = re.compile(r'[؀-ۿݐ-ݿঀ-෿ﭐ-﷿ﹰ-﻿]')

# Silence C-Level Warnings
ALSA_HANDLER_FUNC = ctypes.CFUNCTYPE(None, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p)
def py_alsa_error_handler(filename, line, function, err, fmt): pass
c_alsa_error_handler = ALSA_HANDLER_FUNC(py_alsa_error_handler)
try:
    asound = ctypes.cdll.LoadLibrary('libasound.so')
    asound.snd_lib_error_set_handler(c_alsa_error_handler)
except OSError: pass

JACK_HANDLER_FUNC = ctypes.CFUNCTYPE(None, ctypes.c_char_p)
def py_jack_error_handler(msg): pass
c_jack_error_handler = JACK_HANDLER_FUNC(py_jack_error_handler)
try:
    jacklib = ctypes.cdll.LoadLibrary('libjack.so.0')
    jacklib.jack_set_error_function(c_jack_error_handler)
    jacklib.jack_set_info_function(c_jack_error_handler)
except OSError: pass

# One history per student, not one per device.
#
# Three children sharing this Pi were sharing a single chat_history.json, which
# means each one's lesson few-shot the next one's replies: a Class 11 discussion
# of gravitational fields sat in the window while a Class 5 child asked what
# gravity is, and the model follows the examples in front of it over any
# instruction. Separate files also mean "remember where we got to" is per child,
# which is the point of having profiles at all.
#
# The unprofiled path still reads and writes the original HISTORY_FILE, so a
# device nobody has set up behaves exactly as before.
HISTORY_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "history")

# Which student the in-memory history belongs to. Set by ai_loop when it loads
# one, and read by save_history so the four call sites that save a turn do not
# each have to carry the id -- and so a save can never write one child's turn
# into another child's file.
_history_owner = None


def history_path(user_id):
    if not user_id:
        return HISTORY_FILE
    return os.path.join(HISTORY_DIR, f"{user_id}.json")


# The turns already in the store, by identity. The store keeps an append-only
# log, while chat_history in memory is a rolling window that trim_history()
# shortens, so writing the whole window back every turn would duplicate rows the
# log already has -- only turns not in here get appended.
#
# BY IDENTITY, NOT BY COUNT. This was an index into the window ("everything past
# the Nth turn is new"), and trim_history runs BEFORE every save: once the window
# was full at twelve messages it stayed at twelve, turns[12:] was empty on every
# save after that, and nothing more was ever written. Sahil's log in PostgreSQL
# stopped on 25 Sep while he went on talking to her for five more days. The
# message dicts themselves survive trimming, so "is this exact object one we
# wrote?" stays right however much the window slides.
_history_saved = []


def load_history(user_id=None):
    global _history_owner, _history_saved
    _history_owner = user_id
    rows = store.load_messages(user_id, limit=MAX_HISTORY_TURNS * 2) if user_id else None
    if rows is not None:
        _history_saved = list(rows)
        return rows
    # No store, or no student: the JSON files the device used before. None of
    # these are in the store yet, so all of them go in once it is back.
    _history_saved = []
    path = history_path(user_id)
    if os.path.exists(path):
        with open(path, "r") as f:
            try: return json.load(f)
            except json.JSONDecodeError: return []
    return []


def save_history(chat_history, user_id=None):
    """Persist the turns added since the last save.

    Writes to PostgreSQL when it is up and to the JSON file when it is not, and
    keeps the JSON copy either way: it is what the device falls back to, and a
    fallback that has been stale since the database came up is not a fallback.
    """
    global _history_saved
    owner = _history_owner if user_id is None else user_id
    # A profile deleted from the UI while ai_loop still holds their turns in
    # memory would otherwise be written straight back on the next save -- the
    # database row is gone, so the insert fails, but the JSON fallback copy would
    # be recreated and the "deleted" child would reappear the next time the store
    # was down. No known profile means nothing to save.
    if owner and not any(p.get("user_id") == owner for p in profiles.list_profiles()):
        return
    turns = [m for m in chat_history if m.get("role") in ("user", "assistant")]
    if owner:
        saved = {id(m) for m in _history_saved}
        new_turns = [m for m in turns if id(m) not in saved]
        if not new_turns or store.append_messages(owner, new_turns):
            # The window itself, not the ids: holding the objects keeps their
            # ids from being reused by a new dict while they are still compared.
            _history_saved = turns
    path = history_path(owner)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
    except (OSError, ValueError):
        pass
    with open(path, "w") as f:
        json.dump(chat_history, f)


def active_user_id():
    profile = profiles.active_profile()
    return profile.get("user_id") if profile else None

# Nothing ever asks for an EMOTION: line. The prompt requests ANSWER: and only
# ANSWER:, and all three places that touch the model's output strip the tag back
# off before using it. It survives because the assistant turns already in the
# history carry it, which few-shots the next reply into writing one too -- a tag
# that costs output tokens on every turn, then input tokens for as long as it
# stays in the window, and is read by nobody. Keeping it out of the history is
# what actually stops it: with no examples left to copy, it dies out by itself.
RE_EMOTION_TAG = re.compile(r'^[ \t]*EMOTION:.*\n?', re.IGNORECASE | re.MULTILINE)

# The action tags of rule 7, stripped everywhere text is spoken or remembered.
# The closing bracket is optional on purpose: sentences are handed to the voice
# as they stream in, so a tag can arrive split down the middle, and half a tag
# is just as unspeakable as a whole one.
# A payload may hold one level of [...] of its own (->[heat], \sqrt[3]{x}); see
# RE_ACTION_TAG_NESTED in actions.py. Without that, the strip ended at the inner
# "]" and she read the products of a reaction aloud.
RE_ACTION_TAG_STRIP = re.compile(r'\[\s*ACTION\s*:(?:[^\[\]]|\[[^\[\]]*\]?)*\]?',
                                 re.IGNORECASE)

# "Would you like to see a simulation of it?" -- the question the buttons
# replaced (offer_visual). The prompt forbids it, and still now and then it
# comes out alongside the very button that answers it: measured, one reply in
# ten. So a sentence like this is held back while the reply streams in, and
# only spoken if the reply turns out NOT to put a button up.
_SHOW_WORDS = (r"see|show|look|draw|visuali[sz]e|model|graph|plot|simulation|simulate|"
               r"picture|diagram|reaction|molecule|3d|animation|steps?|step-by-step|"
               r"working|shape")
# The visual word is looked for from the START of the question, so the verb
# that opens it counts: "Want to see it step-by-step?" was spoken over its
# own button, because "want to see" used up the only "see" in it and the
# check then found nothing after. And an offer said as a statement -- "I can
# show you the cube model if you'd like" -- is the same offer.
RE_ASKS_TO_SHOW = re.compile(
    r"^\W*(?:(?:so|and|also|or|now|okay|ok|hey|then)\b[\s,]*)?"
    r"(?=[^?]*\b(?:" + _SHOW_WORDS + r")\b)"
    r"(?:(?:would|do) you (?:like|want)|wanna|want to|want me to|shall (?:i|we)|"
    r"should (?:i|we)|can i|could i|may i|how about|what about)\b[^?]*\?\s*$"
    r"|^\W*(?:(?:and|or|so)\s+)?(?:i can|i could|i'll|i will)\b[^.?!]*\b(?:" + _SHOW_WORDS
    + r")\b[^.?!]*\bif you(?:'d| would)? (?:like|want)\b"
    r"|^\W*let me know if you(?:'d| would)? (?:like|want)\b[^.?!]*\b(?:" + _SHOW_WORDS + r")\b"
    r"|(?:देखना|देखोगे|देखोगी)\s+(?:चाहोगे|चाहोगी|चाहते|चाहती)|(?:दिखाऊँ|दिखाऊं)\s*\?",
    re.IGNORECASE)


def action_tag_spans(text):
    """(start, end) of every action tag in `text`. One still being written runs
    to the end of the text.

    The streaming splitter cuts at sentence ends, and a long tag has them
    inside it -- a worked solution's "take 3 from both sides. Then ..." -- so a
    cut there sent the front of the tag to clean_text_for_tts, which stripped
    it, and the rest, no longer starting with [ACTION:, to the speaker. A cut
    is never made inside one of these."""
    spans, upper, at = [], text.upper(), 0
    while True:
        start = upper.find("[ACTION", at)
        if start < 0:
            return spans
        depth, end = 0, len(text)
        for index in range(start, len(text)):
            if text[index] == "[":
                depth += 1
            elif text[index] == "]":
                depth -= 1
                if depth == 0:
                    end = index + 1
                    break
        spans.append((start, end))
        at = end


# The mood she reports on the first line, for the chip under her face. Tolerant
# of the brackets the model sometimes adds around it.
RE_EMOTION_LINE = re.compile(r'EMOTION:\s*\[?\s*([A-Za-z]+)', re.IGNORECASE)

def remember_reply(chat_history, text):
    """Append an assistant turn, carrying only what a later turn can use.

    The ANSWER: prefix is deliberately kept -- it is the output contract, and
    the surviving examples are what hold the model to it. An empty reply is
    dropped instead of stored: a failed turn that leaves a blank assistant
    message behind teaches the model that blank replies are allowed.

    THE ACTION TAG IS KEPT NOW, AND IT USED TO BE STRIPPED. The reasoning for
    stripping was that a tag in history is a worked example and she would start
    tagging replies that were never meant to do anything. That is true, and it
    is only half of what happens -- because the SENTENCE stays either way. Strip
    the tag off "Here is the graph of y equals x squared." and what is left in
    history is a worked example of promising a picture and drawing nothing, and
    she copies that just as readily.

    Measured by replaying a real conversation from logs/liza.log, four requests
    to plot or change a graph and three questions that only asked to be told,
    three runs each:

        tags stripped   9 of 12 promises drew nothing,  0 of 9 drew unasked
        tags kept       0 of 12 promises drew nothing,  3 of 9 drew unasked

    Both columns are bugs and the left one is the worse: a graph she says she is
    putting up and does not is a student waiting at a blank board. The right
    column is a picture nobody minded. So the tags stay, and the over-drawing is
    held down where it belongs -- in the prompt, in section I and rule 9, which
    say that a question asking to be TOLD something gets words and no tag
    whatever earlier turns in the conversation happen to show."""
    text = RE_EMOTION_TAG.sub('', text or '')
    # "ANSWER: EMOTION: calm\nANSWER: ..." -- the model doubles its own header
    # perhaps one reply in three. The EMOTION is not at the start of a line, so
    # the pattern above walks straight past it and the malformed shape goes into
    # history, where it becomes the example for the next reply and the drift
    # feeds itself. Collapsed here to the single ANSWER: the contract asks for.
    text = re.sub(r'^\s*ANSWER:\s*EMOTION:.*\n+(?=\s*ANSWER:)', '', text,
                  flags=re.IGNORECASE)
    text = text.strip()
    if text:
        chat_history.append({"role": "assistant", "content": text})
    return chat_history

# A turn count cannot bound the payload, only the number of pieces it arrives
# in. One RE-TELL turn is a student reciting from memory for up to
# RETELL_PHRASE_LIMIT_S seconds, so six of those "turns" is an unbounded amount
# of text, and the oldest of them is the least worth paying for on every
# subsequent request.
#
# MEASURED IN UTF-8 BYTES, NOT CHARACTERS, and that is the whole point.
#
# This used to count characters, on the reasoning that the cap "only has to stop
# runaway growth, not be exact". That reasoning was wrong, and it is what made
# the device fail in Hindi specifically: Devanagari costs about 3x the tokens of
# the same character count in Latin, so an identical 6000-character budget
# bought roughly 3x more tokens of Hindi history than of English. On a free tier
# capped at 8000 tokens per minute, two Hindi turns were enough to spend the
# whole allowance and every reply after that came back 429 -- surfacing to the
# student as "I couldn't reach my brain servers" after they switched language,
# and never in English. Reported exactly that way.
#
# UTF-8 bytes are 1 per ASCII character and 3 per Devanagari one, which is the
# ratio that matters here, so the budget now buys the same amount of MODEL for
# either language. Same trick, and the same reasoning, as stt_prompt_size().
MAX_HISTORY_BYTES = int(os.getenv("MAX_HISTORY_BYTES", "6000"))

def trim_history(chat_history):
    if not chat_history: return chat_history
    system_msgs = [m for m in chat_history if m.get("role") == "system"]
    other_msgs = [m for m in chat_history if m.get("role") != "system"]
    if len(other_msgs) > MAX_HISTORY_TURNS * 2:
        other_msgs = other_msgs[-(MAX_HISTORY_TURNS * 2):]
    # Drop whole turns from the oldest end until the rest fits. The newest turn
    # is never dropped, however long it is: it is what the student just said,
    # and answering without it is worse than paying for it.
    def size(message):
        return len((message.get("content") or "").encode("utf-8"))

    total = sum(size(m) for m in other_msgs)
    while len(other_msgs) > 1 and total > MAX_HISTORY_BYTES:
        total -= size(other_msgs[0])
        other_msgs.pop(0)
    return system_msgs + other_msgs



def _cleanup(*_args):
    stop_playback_event.set()
    with subprocess_lock:
        for proc in state.active_subprocesses:
            try: proc.terminate()
            except Exception: pass
        state.active_subprocesses.clear()
    try: audio_queue.put_nowait(None)
    except Exception: pass

def _cleanup_and_exit(signum, _frame):
    """Clean up, then actually die.

    Installing _cleanup itself as the handler (what this used to do) silently
    turned Liza into a process that cannot be stopped: Python replaces the
    default terminate action with the handler, so once the handler returned the
    process simply carried on. `kill`, `timeout` and a systemd restart all
    appeared to work and left the old instance running -- and the old instance
    still owns the microphone, so the "restarted" Liza gets an ALSA busy error
    and never hears a thing. Observed here: two survivors of `timeout` holding
    the capture device between them.

    os._exit rather than sys.exit because this runs on whichever thread took the
    signal: SystemExit would only unwind that one thread, and the daemon threads
    plus a blocking PyAudio read would keep the process up regardless."""
    _cleanup()
    os._exit(128 + signum)

atexit.register(_cleanup)
signal.signal(signal.SIGTERM, _cleanup_and_exit)
signal.signal(signal.SIGINT, _cleanup_and_exit)

# How far past its OWN budget a read may run before the device is called wedged.
# The budget is timeout + phrase_time_limit, which is what recognizer.listen()
# promises to return within, so this is pure margin for ALSA setup and a busy
# Pi -- not a guess at how long a listen ought to take.
MIC_STALL_GRACE_S = float(os.getenv("MIC_STALL_GRACE_S", "10"))

def start_mic_watchdog(get_state, mic_device=None):
    """Notices a wedged capture device, and puts it back.

    PyAudio's read() is a blocking C call, so recognizer.listen()'s timeout and
    phrase_time_limit cannot fire if the device stops delivering audio: the read
    never returns, the loop never comes round, and Liza goes deaf for the rest
    of the session with no error anywhere. The UI is on the Tk thread so it
    carries on animating, which is exactly why this looks like "she just stopped
    hearing me" rather than like a crash.

    Holding the stream open (see HeldMicrophone) is what makes this rare. This
    is the backstop for the rest: a dongle bumped on its cable, or a USB reset.
    Re-opening from THIS thread is deliberate -- the loop's own thread is the one
    stuck inside the read and cannot do anything about it. Tearing the PCM down
    underneath that read is what makes it return."""
    def watch():
        warned_generation = None
        while True:
            time.sleep(5)
            started, budget = get_state()
            if not started:
                continue
            blocked = time.time() - started
            if blocked <= budget + MIC_STALL_GRACE_S:
                continue
            if mic_device is None:
                if warned_generation != "static":
                    print(f"[WATCHDOG] Microphone read blocked {blocked:.0f}s against a "
                          f"{budget:.0f}s budget -- the capture device is wedged. "
                          f"Restart Liza.", flush=True)
                    warned_generation = "static"
                continue
            # Only once per wedge: reopen() bumps the generation, so a device
            # that stalls again later is treated as a new event and retried,
            # while one that is simply slow to unblock is not hammered.
            if warned_generation == mic_device.generation:
                continue
            warned_generation = mic_device.generation
            print(f"[WATCHDOG] Microphone read blocked {blocked:.0f}s against a "
                  f"{budget:.0f}s budget; re-opening the capture device.", flush=True)
            try:
                mic_device.reopen()
                print("[WATCHDOG] Capture device re-opened.", flush=True)
            except Exception as exc:
                print(f"[WATCHDOG] Could not re-open the microphone: {exc}", flush=True)
    threading.Thread(target=watch, daemon=True).start()

def _log_thread_crash(args):
    """A dead worker thread is invisible from the UI -- the screen keeps
    animating while nothing listens any more, which is exactly how the wake-word
    crash went unnoticed. Make it loud instead."""
    print(f"[CRASH] Thread {getattr(args.thread, 'name', '?')} died:", flush=True)
    traceback.print_exception(args.exc_type, args.exc_value, args.exc_traceback)

threading.excepthook = _log_thread_crash

def interrupt_playback():
    stop_playback_event.set()
    
    with subprocess_lock:
        for proc in state.active_subprocesses:
            try: proc.terminate()
            except Exception: pass
        state.active_subprocesses.clear()
    
    while not audio_queue.empty():
        try: audio_queue.get_nowait()
        except Exception: pass
        audio_queue.task_done()

    # Release the player from the dead response so the next one starts on a fresh pipeline.
    audio_queue.put("[END_OF_RESPONSE]")

    stop_playback_event.clear()


def her_voice_just_started():
    """True until her voice has been coming out of the speaker for
    BARGE_IN_LEAD_S. Counted from the first chunk of AUDIO, not from when the
    reply was picked up -- see state.speaker_live -- so the wait for Cartesia's
    first chunk is not spent as if she had been talking all along."""
    return (not speaker_live.is_set()
            or time.time() - state.speaker_live_at < BARGE_IN_LEAD_S)


# How long after a barge-in the reply it cut can still be picked back up. Past
# this, finishing an old answer would be the stranger thing to do.
CUT_REPLY_RESUME_S = 20.0
# When a reply was last picked back up. A reply that is cut AGAIN soon after
# being resumed is not resumed a second time: whatever keeps cutting it (a
# radio, a crowd) would otherwise have her start the same answer over and over.
_resumed_at = [0.0]


def remember_cut_reply():
    """Called as barge-in cuts a reply, BEFORE interrupt_playback()."""
    if time.time() - _resumed_at[0] < CUT_REPLY_RESUME_S:
        state.cut_reply = None
        return
    state.cut_reply = (time.time(), unspoken_lines())


def resume_cut_reply(why):
    """Finish a reply that barge-in cut, when what cut it turns out not to have
    been the student: her own voice coming back (the echo guard caught it), a
    noise, or nothing at all. True if the rest of the reply was queued again.

    Without this, a false barge-in cost the student the whole answer: it was on
    the board, she never said it, and she sat listening to the room -- and
    answered whatever she heard there instead. Reported as "she goes to
    thinking, then back to listening without speaking, then listens to random
    things". The line that was cut is said again from its start.
    """
    cut, state.cut_reply = state.cut_reply, None
    if not cut:
        return False
    cut_at, lines = cut
    fillers = {line for options in THINKING_FILLERS.values() for line in options}
    lines = [line for line in lines if spoken_parts(line)[0] not in fillers]
    if not lines or time.time() - cut_at > CUT_REPLY_RESUME_S:
        return False
    print(f"[BARGE-IN] That was {why}, not the student; finishing the reply.",
          flush=True)
    _resumed_at[0] = time.time()
    for line in lines:
        audio_queue.put(line)
    audio_queue.put("[END_OF_RESPONSE]")
    return True


# ---------------------------------------------------------------------------
# RE-TELL: what the examiner is given, and what is kept of the verdict
# ---------------------------------------------------------------------------
RETELL_REFERENCE_CHARS = 1800   # billed on the verdict turn only, never after


def retell_reference(chat_history, turns=6):
    """What she taught earlier, newest last, for finding what they left OUT.

    The verdict request is deliberately cut down to the system prompt and the
    request -- with the whole history attached it marked the earlier CO-TELL
    conversation instead of the recitation. So this is handed over separately,
    labelled in the prompt as reference and never as something they said.
    Without it the examiner could only say what was right in a recitation,
    never what was missing from it, which is the half a student asked for:
    "tell me what I missed".
    """
    taught = []
    for message in reversed(chat_history or []):
        if message.get("role") != "assistant":
            continue
        content = RE_ACTION_TAG_STRIP.sub("", RE_EMOTION_TAG.sub("", message.get("content") or ""))
        content = content.replace("ANSWER:", " ").strip()
        if content:
            taught.append(content[:420])
        if len(taught) >= turns:
            break
    text = "\n".join(f"- {t}" for t in reversed(taught))[-RETELL_REFERENCE_CHARS:]
    return text or "None: nothing was taught earlier in this conversation."


def retell_past(user_id, limit=3):
    """Their last few re-tell results, for "have they fixed last time's focus"."""
    try:
        rows = [r for r in (store.recent_activities(user_id, limit=60) or [])
                if r.get("kind") == "retell"][:limit]
    except Exception:
        rows = []
    if not rows:
        return "None: this is their first re-tell."
    lines = []
    for row in rows:
        score = (f"{row['score']}/{row.get('out_of') or 10}"
                 if row.get("score") is not None else "no score")
        lines.append(f"- {row.get('topic')}: {score}; focus was: {row.get('detail') or '-'}")
    return "\n".join(lines)


def is_report_tag(name, param):
    return (name or "").lower() == "show_visual" and \
        visuals.resolve_kind((param or "").partition("|")[0]) == "report"


def record_retell(param, language):
    """Write the verdict's report card into the progress log."""
    report = visuals.parse_report((param or "").partition("|")[2])
    if not report["topic"]:
        return
    focus = report["focus"] or "; ".join(report["weak"][:2]) or None
    try:
        store.record_activity(active_user_id(), "retell", report["topic"],
                              detail=focus, score=report["score"],
                              out_of=report["out_of"] if report["score"] is not None else None,
                              language=language)
        print(f"[RE-TELL] Recorded: {report['topic']} "
              f"{report['score']}/{report['out_of']}, focus: {focus}", flush=True)
    except Exception as exc:
        print(f"[RE-TELL] Could not record the result ({exc}).", flush=True)

# ==========================================
# Language Routing (Hindi / English / Hinglish)
# ==========================================
# Groq reports full language names ("Hindi", "Urdu"), not ISO codes. Urdu and Hindi
# are the same spoken language, so a student speaking Hindi is routinely reported as
# either one; both mean "reply in Hindi" here.
HINDI_STT_ALIASES = {"hi", "hin", "hindi", "ur", "urd", "urdu"}

# The only languages this device speaks. Whisper auto-detects across all ~99 of
# them, and on a short or noisy clip it will confidently pick one nobody in the
# room is speaking -- observed turning a plain English question into Spanish
# ("¿Quién es Yemi?"). That is not a harmless mislabel: the wrong transcript is
# answered as if it were real, the reply is written in that language, and it
# then sits in chat_history where it few-shots every later turn into Spanish
# too, outvoting the "Reply in English only" system instruction. Anything
# outside this set is re-read with the language forced; see the re-read below.
STT_ALLOWED_LANGUAGES = {"en", "eng", "english"} | HINDI_STT_ALIASES

# Everyday Hindi written in Latin letters: what makes a Latin transcript Hinglish
# rather than English.
RE_ROMAN_HINDI = re.compile(
    r'\b(?:hai|hain|kya|kyu|kyun|kyon|nahi|nahin|mujhe|mujhko|mera|meri|mere|tum|tumhe|'
    r'aap|aapko|kaise|kaisa|kaisi|karo|karna|karta|karti|batao|bataiye|samjhao|'
    r'hota|hoti|tha|thi|raha|rahi|rahe|wala|wali|kaun|kahan|kab|kitna|kitne|'
    r'accha|acha|theek|thik|haan|bhi|aur|lekin|matlab|yaar|bhai|dikhao|chahiye)\b',
    re.IGNORECASE)


# ASKING her for a language, which then holds until they ask for the other.
# Before this, "switch to English" bought exactly one English reply: the next
# turn was routed off the transcript again, and Indian-accented English comes
# back from Whisper in Devanagari often enough ("वोट इद एलेक्ट्रिसिटी" for
# "what is electricity") that she was back in Hindi a sentence later --
# logs/liza.log, 15:28 and 16:00-16:01, a student asking for English three
# times in two minutes. She had even said "I will stick to English from now
# on", and then didn't.
#
# The verbs are imperatives on purpose. "मछली को इंग्लिश में क्या बोलते हैं?"
# (what is fish called in English) is a question about a word, and bolte /
# kehte / "called" / "say" are how that question is asked -- none are here.
_LANG_ENGLISH = r'(?:english|inglish|इंग्लिश|इंगलिश|अंग्रेज़ी|अंग्रेजी)'
_LANG_HINDI = r'(?:hindi|हिंदी|हिन्दी)'
_LANG_ASK = (r'(?:\b(?:speak|talk|reply|answer|switch|stick|continue|respond|'
             r'baat|bolo|boliye|bolna|bologi|bolegi|samjhao|samjhaiye)\w*'
             r'|बात|बोलो|बोलिए|बोलना|बोलोगी|बोलेंगी|बोलिये|जवाब|समझाओ|समझाइए)')
RE_ASK_FOR_ENGLISH = re.compile(
    _LANG_ASK + r'[^.?!।]{0,30}?' + _LANG_ENGLISH + '|'
    + _LANG_ENGLISH + r'[^.?!।]{0,25}?' + _LANG_ASK, re.IGNORECASE)
RE_ASK_FOR_HINDI = re.compile(
    _LANG_ASK + r'[^.?!।]{0,30}?' + _LANG_HINDI + '|'
    + _LANG_HINDI + r'[^.?!।]{0,25}?' + _LANG_ASK, re.IGNORECASE)

# The language they asked for, or None to follow whatever they speak. Per
# session of the process and cleared on Switch User: one child's "English
# please" is not the next child's.
_language_preference = [None]


def remember_language_request(text):
    """Note a request to change language. Returns the language asked for, or None."""
    wants_english = bool(RE_ASK_FOR_ENGLISH.search(text or ""))
    wants_hindi = bool(RE_ASK_FOR_HINDI.search(text or ""))
    if wants_english == wants_hindi:
        return None                  # neither, or "not Hindi, English" -- unclear
    asked = "en" if wants_english else "hi"
    if _language_preference[0] != asked:
        print(f"[LANGUAGE] Asked for {'English' if asked == 'en' else 'Hindi'}; "
              f"holding it until asked otherwise.", flush=True)
    _language_preference[0] = asked
    return asked


def language_preference():
    return _language_preference[0]


def forget_language_preference():
    _language_preference[0] = None


# English, written in Devanagari. On an Indian accent Whisper often decides the
# LANGUAGE is Hindi and then spells the English words it heard in Hindi letters
# -- "वोट इद एलेक्ट्रिसिटी", "आप मुझे फिश क्या कहते हैं" -- and a reply routed
# off the script is in Hindi to a student who spoke English. These are the
# small English words that only turn up in Devanagari that way; none of them
# is a Hindi word ("इस", "इन", "ए", "नो" are, and are left out).
ENGLISH_IN_DEVANAGARI = {
    "व्हाट", "वॉट", "वाट", "वोट", "व्हाट्स", "वॉट्स", "इज़", "इज", "इद", "इट",
    "इट्स", "द", "दी", "हाउ", "व्हाई", "वाई", "व्हेयर", "वेयर", "व्हेन", "वेन",
    "हू", "कैन", "कॅन", "यू", "योर", "टेल", "मी", "अबाउट", "प्लीज़", "प्लीज",
    "एक्सप्लेन", "डू", "डज़", "डज", "डिड", "आई", "दिस", "दैट", "वी", "दे",
    "आर", "ऑफ", "ऑफ़", "विद", "विथ", "फ्रॉम", "एंड", "थैंक", "थैंक्स", "शो",
    "ड्रॉ", "गिव", "येस", "स्पीक", "टॉक", "व्हिच", "विच", "हैव", "हैज़", "वाज़",
    "वॉज़", "कुड", "वुड", "शुड", "नॉट", "डोंट", "वांट", "मीनिंग",
}
RE_DEVANAGARI_WORD = re.compile(r'[\u0900-\u0963\u0966-\u097f]+')


def looks_like_english_in_devanagari(text):
    """True when a Devanagari transcript is mostly English words spelled in
    Hindi letters, so the audio is worth reading again as English."""
    words = RE_DEVANAGARI_WORD.findall(text or "")
    hits = sum(word in ENGLISH_IN_DEVANAGARI for word in words)
    return hits >= 2 and hits >= 0.4 * len(words)


def detect_user_language(text, stt_language=None):
    """What the student just spoke, used to steer the reply: 'hi', 'en' or 'hinglish'.

    A language they have ASKED for wins over what they spoke; see
    remember_language_request."""
    if _language_preference[0]:
        return _language_preference[0]
    has_devanagari = bool(RE_DEVANAGARI.search(text))
    has_latin_words = bool(RE_LATIN_WORD.search(text))
    stt_language = (stt_language or "").strip().lower()
    stt_says_hindi = stt_language in HINDI_STT_ALIASES

    if has_devanagari and has_latin_words: return "hinglish"
    if has_devanagari: return "hi"
    # Whisper heard Hindi but wrote it in Latin letters, i.e. romanised Hinglish
    # -- but only if there is Hindi in it. Whisper's language tag on a short,
    # accented English clip is unreliable: "You have to stick in English." and
    # "Are you listening?" both came back tagged Hindi, and were answered in
    # Hinglish.
    if stt_says_hindi and RE_ROMAN_HINDI.search(text): return "hinglish"
    return "en"

def detect_tts_language(text):
    """Which Cartesia voice language a sentence should be spoken in: by its
    script, and Devanagari is Marathi for a Marathi speaker."""
    return languages.language_of_text(text, home_language())


def home_language():
    """The active student's home language (languages.py); "hi" by default."""
    return languages.code_of(profiles.active_profile())


def reply_language_for(text, stt_language, user_language):
    """user_language ("en"/"hi"/"hinglish", which every canned line is keyed
    by), or the home language when they spoke it -- for the reply only."""
    home = home_language()
    if home == "hi" or _language_preference[0]:
        return user_language
    heard = (stt_language or "").strip().lower()
    if heard in languages.whisper_names(home) or (home != "mr" and languages.script_re(home).search(text or "")):
        return home
    return user_language



# Set once the API has rejected one of the tuning parameters below, so the
# fallback is paid for at most once per run instead of on every single turn.
_chat_tuning_supported = True

RE_RETRY_AFTER = re.compile(r"try again in ([0-9.]+)s")

def memory_completion(messages):
    """One small, unstreamed answer, for friend_memory. Raises on failure."""
    c = openrouter_client.with_options(max_retries=0)
    kwargs = {"model": LLM_MODEL, "messages": messages, "stream": False,
              "max_tokens": 700, "temperature": 0}
    response = (c.chat.completions.create(**LLM_TUNING, **kwargs)
                if _chat_tuning_supported else c.chat.completions.create(**kwargs))
    return response.choices[0].message.content or ""


def remember_about_them(text, chat_history):
    """Hand what they just said to friend_memory, with her last line for context."""
    try:
        profile = profiles.get_active_profile()
    except Exception:
        return
    last = next((m.get("content", "") for m in reversed(chat_history)
                 if m.get("role") == "assistant"), "")
    last = RE_ANSWER_PREFIX.sub("", re.sub(r"EMOTION:.*\n?", "", last)).strip()
    friend_memory.learn_later(profile, text, last[:300], memory_completion)


def live_language():
    """"hi" or "en" for a line she starts herself: whatever she spoke last."""
    return "hi" if re.search(r"[\u0900-\u097F]", (state.last_spoken_text or "")[-80:]) else "en"


def watch_live(ui):
    """The live call: while the camera is on, look every few seconds, and leave
    a remark for ai_loop when watching.decide says a friend would speak.

    Only while she is listening. A look taken during her own answer would have
    her commenting on a face that was reacting to her."""
    memory, last_frame, looked_at, wait = {}, None, 0.0, 0.0
    while True:
        time.sleep(1.0)
        try:
            if not camera.live():
                if memory:
                    memory, last_frame, wait, state.watching = {}, None, 0.0, ""
                continue
            now = time.time()
            if (now - looked_at < wait or ui.current_state != "listening"
                    or ui.current_mode == "RE-TELL" or state.pending_remark):
                continue
            image = camera.glance()
            if image is None:
                continue
            small = image.convert("L").resize((32, 32))
            if (last_frame is not None and now - looked_at < watching.STILL_S
                    and ImageStat.Stat(ImageChops.difference(small, last_frame)).mean[0] < 3):
                continue                    # nothing has moved since
            last_frame, looked_at = small, now
            profile = profiles.get_active_profile() or {}
            language = live_language()
            blob = io.BytesIO()
            image.save(blob, "JPEG", quality=80)
            url = "data:image/jpeg;base64," + base64.b64encode(blob.getvalue()).decode()
            reply = openrouter_client.with_options(max_retries=0, timeout=12).chat.completions.create(
                model=watching.CHECK_MODEL if watching.to_confirm(memory) else watching.MODEL,
                max_tokens=600, temperature=0,
                extra_body={"reasoning": REASONING_OFF, **LLM_PROVIDER},
                messages=[{"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": url}},
                    {"type": "text", "text": watching.prompt(
                        profile.get("name"), profile.get("class"), language, memory)}]}])
            seen = watching.read(reply.choices[0].message.content)
            if seen is None or not camera.live():
                continue
            if seen["person"] or seen["page"]:
                camera.touch()
            wait = watching.next_look(seen, memory)
            if state.last_turn_at > now or ui.current_state != "listening":
                continue                    # they have moved on while she was looking
            memory, line, mood, studied = watching.decide(
                seen, memory, now, language, profile.get("name") or "")
            state.watching = watching.summary(memory, now)
            print(f"[WATCH] {seen['mood']}{', ' + seen['topic'] if seen['topic'] else ''}"
                  f"{', mistake' if seen['mistake'] else ''}{'' if seen['person'] else ', nobody in view'}.", flush=True)
            if studied:
                store.record_activity(profile.get("user_id"), "lesson", studied, detail="studied with the camera on")
            if line:
                state.pending_remark = (line, mood, time.time())
        except Exception as exc:
            wait = 30.0                     # a bad network is not worth a look every second
            looked_at = time.time()
            print(f"[WATCH] Could not look ({str(exc)[:120]}).", flush=True)


def start_chat_stream(messages, attempts=3, max_tokens=None, tuning=None):
    """Open the streaming completion for a reply. One funnel, so the model, its
    tuning and its rate-limit handling live in exactly one place.

    reasoning_effort: gpt-oss-120b is a reasoning model, so before it emits any
    of ANSWER: it writes itself a private chain of thought, and nothing
    downstream can start until it does -- no sentence, so no Cartesia request,
    so no audio. "low" is the honest setting for what this device does: spoken
    answers of one to four sentences, to questions a knowledgeable person
    answers without stopping to think.

    Measured on this account, low is NOT a large first-token win: against a
    short prompt, low/medium/high came out at 0.54/0.47/0.44s average, which is
    inside the noise. Keep it anyway, for the reason below -- reasoning tokens
    are billed and rate-limited output tokens, and this device has very few to
    spend. Do not expect it to make her feel faster on its own.

    LLM_TUNING is where thinking is turned off, and the measurements behind
    that are with it at the top of this file. `tuning` and `max_tokens` replace
    it and LLM_MAX_TOKENS for one call -- a question about the board's page
    thinks first and needs room for the working (see board_tuning). Note that Groq's reasoning_format
    has no place here: the OpenAI SDK rejects the keyword outright, raising
    before the request is even sent, which is what the TypeError branch below
    exists to survive.

    RATE LIMIT HANDLING: with_options(max_retries=0) because THIS function owns
    retrying. Left at the SDK default it retries 429s twice inside the call with
    exponential backoff on an exhausted key/rate limit, taking 26-30 seconds
    before the next attempt. Turning the SDK's retries off makes this loop the
    only one, and its total wait bounded at roughly 7.5s -- long, but inside the
    25s deadline in ai_loop and honest about failing after it.
    """
    global _chat_tuning_supported
    kwargs = {
        "model": LLM_MODEL,
        "messages": messages,
        "stream": True,
        # Devanagari costs roughly 3x the tokens of the same English, so a
        # cap tuned for English truncates Hindi mid-word. Brevity is enforced
        # by the prompt instead; this is only a runaway guard.
        "max_tokens": max_tokens or LLM_MAX_TOKENS,
        # 0.7 was a storyteller's setting on a device mostly asked for facts,
        # and it shows in logs/liza.log as confident answers to garbled
        # questions. Low enough to stay on what it knows, not so low that every
        # reply opens the same way.
        "temperature": LLM_TEMPERATURE,
    }

    def fire():
        c = openrouter_client.with_options(max_retries=0)
        if _chat_tuning_supported:
            return c.chat.completions.create(
                **(LLM_TUNING if tuning is None else tuning), **kwargs)
        return c.chat.completions.create(**kwargs)

    for attempt in range(attempts):
        limited = None
        try:
            return fire()
        except Exception as exc:
            status = getattr(exc, "status_code", None) or getattr(
                getattr(exc, "response", None), "status_code", None)

            # The tuning parameters are unsupported -- either the model is not a
            # reasoning model (4xx from the API) or the SDK refused the kwarg
            # before sending (TypeError, which carries no status at all). Drop
            # them and go again, rather than failing every turn for the rest of
            # the run.
            if _chat_tuning_supported and (
                    isinstance(exc, TypeError)
                    or (status is not None and 400 <= status < 500
                        and status != 429)):
                _chat_tuning_supported = False
                print(f"[LLM] {LLM_MODEL} rejected the latency settings "
                      f"({exc}); continuing without them.", flush=True)
                return fire()

            # A rate limit or transport failure (timeout, dropped connection).
            if status == 429 or status is None:
                limited = exc
                if attempt < attempts - 1:
                    continue
                raise limited

            raise

        # Extract retry-after if the API provided one.
        hit = RE_RETRY_AFTER.search(str(limited))
        rate_limited = "429" in str(limited) or "rate_limit" in str(limited).lower()
        wait = min(float(hit.group(1)) + 0.15 if hit else 1.0,
                   LLM_RETRY_MAX_WAIT_S) if rate_limited else 0.4
        print(f"[LLM] Request failed "
              f"({'rate limited' if rate_limited else 'transport'}); waiting "
              f"{wait:.1f}s (attempt {attempt + 1} of {attempts}).", flush=True)
        time.sleep(wait)


def fetch_weather():
    """Current conditions from OpenWeatherMap, or None if it is not configured."""
    if not WEATHER_API_KEY:
        return None

    response = requests.get(
        "https://api.openweathermap.org/data/2.5/weather",
        params={"q": WEATHER_CITY, "appid": WEATHER_API_KEY, "units": "metric"},
        timeout=10
    )
    response.raise_for_status()
    data = response.json()
    return {
        "temp": round(data["main"]["temp"]),
        "feels": round(data["main"]["feels_like"]),
        "high": round(data["main"]["temp_max"]),
        "low": round(data["main"]["temp_min"]),
        "humidity": data["main"]["humidity"],
        "desc": data["weather"][0]["main"],
        "icon": data["weather"][0]["icon"],
        "city": data["name"]
    }

def weather_worker():
    while True:
        try:
            reading = fetch_weather()
            if reading:
                print(f"[WEATHER] {reading['city']} {reading['temp']}C {reading['desc']}", flush=True)
                ui_call(lambda r=reading: state.ui_instance.set_weather(r))
        except Exception as exc:
            print(f"[WEATHER ERROR] {exc}", flush=True)
        time.sleep(WEATHER_REFRESH_S)

# ==========================================
# Full-Screen UI
# ==========================================
EMOTION_STYLE = {
    "happy": "#F59E0B", "excited": "#EC4899", "proud": "#7C3AED",
    "curious": "#0EA5E9", "encouraging": "#14B8A6", "thoughtful": "#6366F1",
    "calm": "#10B981", "concerned": "#F97316", "sorry": "#94A3B8",
    "playful": "#D946EF", "neutral": "#8891A8",
}

# ...AND HOW EACH ONE IS SPOKEN.
#
# The emotion line has only ever been a colour on her face. The prompt says so
# in as many words -- "Shown on your face, NEVER spoken aloud" -- and it was
# read, painted, and thrown away, so every reply came out of the speaker in
# exactly the same voice whatever she had just decided she felt about it. The
# KG screens have had emotion-aware delivery since they were written; the
# conversation the rest of the device is built around has not.
#
# Cartesia takes this as a generation parameter, so it changes the DELIVERY and
# never the words -- see the note above KG_EMOTIONS. Only emotion names already
# proven to work on this account are used; the eleven the prompt offers are
# mapped onto them rather than sent through.
#
# The speeds are a much narrower band than the KG story table, and deliberately:
# a story is read, a conversation is spoken. Measured on this account, the same
# sentence came back at 4.00s at the old speed="fast", 4.08s at 1.00 and 3.84s
# at 1.10 -- so moving the default reply from the "fast" preset to 1.00 costs
# two per cent, which is nothing, and the whole audible range here is about
# eight. As with the KG table, the emotion name does most of the work and the
# speed is seasoning.
EMOTION_VOICE = os.getenv("EMOTION_VOICE", "1") != "0"
EMOTION_DELIVERY = {
    "excited":     {"emotion": "excited",       "speed": 1.08, "volume": 1.10},
    "playful":     {"emotion": "excited",       "speed": 1.05, "volume": 1.05},
    "happy":       {"emotion": "affectionate",  "speed": 1.02, "volume": 1.05},
    "encouraging": {"emotion": "enthusiastic",  "speed": 1.02, "volume": 1.05},
    "proud":       {"emotion": "proud",         "speed": 1.00, "volume": 1.08},
    "neutral":     {"speed": 1.00, "volume": 1.00},
    "curious":     {"emotion": "curious",       "speed": 0.99, "volume": 1.00},
    "thoughtful":  {"emotion": "contemplative", "speed": 0.97, "volume": 1.00},
    "calm":        {"emotion": "calm",          "speed": 0.97, "volume": 0.98},
    "concerned":   {"emotion": "contemplative", "speed": 0.95, "volume": 0.98},
    "sorry":       {"emotion": "sad",           "speed": 0.95, "volume": 0.96},
}


def emotion_delivery(mood):
    """The Cartesia generation_config for a mood word, or None.

    None means "say it however you would have", which is what happens with
    EMOTION_VOICE=0 and for any word the model invents outside the eleven it was
    given. Never raises on a word it has not seen: a mood is a nicety, and a
    reply that does not get spoken because of one is not.
    """
    if not EMOTION_VOICE:
        return None
    return EMOTION_DELIVERY.get((mood or "").strip().lower(),
                                EMOTION_DELIVERY["neutral"])

# THE SAME WORD, BUT WITH THE "EMOTION:" LABEL MISSING.
#
# The contract asks for "EMOTION: curious" on its own line and the strip above
# is anchored to that label. Gemini honours it most of the time and then
# intermittently does not, emitting the bare word and the answer under it --
# observed on this device, spoken aloud, "Curious" and then the reply, and
# "Thoughtful" and then the reply. With no label there was nothing for the
# EMOTION: strip to match, so the mood word went to the speaker as if it were
# the first word of the answer.
#
# ANCHORED TO A LINE OF ITS OWN, and that is the whole safety of it: "sorry" and
# "concerned" are ordinary words, and "Sorry, I can't check the volume" is a
# real answer that has to survive intact. A word alone on the first line is a
# label; the same word followed by anything else on that line is speech.
RE_BARE_EMOTION_LINE = re.compile(
    r'^[ \t]*(?:' + '|'.join(EMOTION_STYLE) + r')[ \t]*[.!]?[ \t]*\r?\n',
    re.IGNORECASE)

# And the third shape it takes: the word with a COLON, inline, running straight
# into the answer -- "Curious: That's a great topic to jump into.", "Concerned:
# You correctly identified...". Seen all through the co-tell and re-tell logs,
# spoken aloud every time, because the line above needs a newline after the word
# and there is none here.
#
# The colon is what makes this safe to strip where a bare word inline would not
# be. "Sorry, I can't" is speech; "Sorry:" at the very start of a reply is a
# label, because nobody says a colon out loud.
RE_INLINE_EMOTION_TAG = re.compile(
    r'^[ \t]*(?:' + '|'.join(EMOTION_STYLE) + r')[ \t]*:[ \t]*',
    re.IGNORECASE)

# A first line that is only a mood, however it is dressed: "EMOTION: curious",
# "curious", "ANSWER: encouraging", "EMOTION: [calm]".
RE_MOOD_ONLY_LINE = re.compile(
    r'^[ \t]*(?:ANSWER:[ \t]*)?(?:EMOTION:[ \t]*)?\[?[ \t]*(' + '|'.join(EMOTION_STYLE)
    + r')[ \t]*\]?[ \t]*[.!]?[ \t]*$', re.IGNORECASE)
# Long enough, with no label in sight, that it can only be the answer itself.
ANSWER_WITHOUT_LABEL_CHARS = 40
# Gemini's own reasoning, leaked into the reply under a first line that just
# says "thought". Once in 494 replies, and that once (18:07 on 2026-09-25) she
# read out "The show_visual action has molecule for individual molecules..."
# for forty seconds until the student tapped Stop: the line is not a mood, so
# answer_without_prefix took the whole reasoning for the answer. Nothing under
# that line is spoken until an ANSWER: arrives; with none, LOST_THREAD_LINES.
RE_THOUGHT_LEAK = re.compile(r'^\s*(?:thought|thoughts|thinking)\s*:?[ \t]*\n', re.IGNORECASE)


def answer_without_prefix(text):
    """(mood or None, the answer so far) for a reply that has not said
    "ANSWER:", once it can be read as one; None while it is still ambiguous.

    The contract is "EMOTION: x" then "ANSWER: ...", and the model does not
    always keep it. From logs/liza.log, 'EMOTION: thoughtful\\nCarbon dioxide
    doesn't have...' -- no ANSWER: at all. The streaming splitter waited for
    one that never came, so nothing was spoken until the whole reply had
    arrived, and then all of it went to the speaker as ONE line: slower to
    start, and when barge-in cut it, "finish the reply" had only one line to
    go back to and started the whole answer again from the top.
    """
    first, newline, rest = text.partition("\n")
    if newline:
        if RE_THOUGHT_LEAK.match(text):
            return None
        mood = RE_MOOD_ONLY_LINE.match(first)
        if mood:
            return mood.group(1).lower(), rest
        if re.match(r'\s*(?:EMOTION|SEARCH)\s*:', first, re.IGNORECASE):
            return None
        return None, text
    head = text.lstrip()
    if len(head) >= ANSWER_WITHOUT_LABEL_CHARS and not re.match(
            r'(?:EMOTION|ANSWER|SEARCH)\b', head, re.IGNORECASE):
        return None, text
    return None

# Which cached mascot animation plays for each app state.
# ==========================================
# Core AI Functions
# ==========================================




# no_speech_prob is deliberately NOT used. It reads 0.045 on pure digital
# silence when a prompt is supplied -- the prompt suppresses it -- which makes it
# worse than useless here: highest confidence exactly where the invention is.



def clean_text_for_tts(text):
    # FIRST, before the bracket stripping at the end of this function: that only
    # removes the brackets themselves, so an action tag reaching it comes out of
    # the speaker as the words "ACTION stop media".
    clean = RE_ACTION_TAG_STRIP.sub('', text)
    clean = re.sub(r'VISUAL:.*', '', clean, flags=re.IGNORECASE)
    clean = re.sub(r'EMOTION:.*', '', clean, flags=re.IGNORECASE)
    # Before the mood-line strips below, so "ANSWER: encouraging\n..." -- the
    # label on the wrong line -- is recognised as a mood line and not spoken.
    clean = RE_ANSWER_PREFIX.sub('', clean)
    # Then the same thing with the label dropped; see RE_BARE_EMOTION_LINE.
    # After the line above, so a well-formed "EMOTION: curious" is already gone
    # and this only ever sees the malformed shape it exists for.
    clean = RE_BARE_EMOTION_LINE.sub('', clean.lstrip('\n'), count=1)
    clean = RE_INLINE_EMOTION_TAG.sub('', clean.lstrip('\n'), count=1)
    clean = RE_ANSWER_PREFIX.sub('', clean)

    # Drop a leading greeting only when a real answer follows it. A reply that is
    # nothing but "Hello!" must survive, or the student is met with silence. Re-capitalise
    # what is left so "Hello, how can I help?" is not spoken as "how can I help?".
    trimmed = RE_GREETING_PREFIX.sub('', clean).lstrip()
    if trimmed:
        if trimmed[0].islower() and not trimmed[1:2].isupper():
            trimmed = trimmed[0].upper() + trimmed[1:]
        clean = trimmed

    clean = RE_EMOJI.sub('', clean)
    # A SPACED asterisk is multiplication, not markdown, and the strip below
    # deletes it. Observed in the log: "F = G * (m1 * m2) / r²" was spoken as
    # "F = G  (m1  m2) / r²" -- the equation read out with the operator missing,
    # which is worse than not reading it at all. Markdown emphasis has no spaces
    # around its asterisks, so this cannot touch **bold**.
    # No spaces added: the pattern already requires whitespace either side,
    # so adding them again gives "G  times  (".
    clean = RE_TIMES_SIGN.sub('times', clean)
    return clean.replace('*', '').replace('_', '').replace('#', '').replace('`', '').replace('[', '').replace(']', '').strip()

THINKING_FILLER_ENABLED = os.getenv("THINKING_FILLER", "1") != "0"
# 1.6s was set against a first-token time of 0.9s, which turned out to have been
# measured against a two-line prompt rather than the real one. Against the real
# prompt the model has never once answered that fast, so the line fired on every
# single turn and became a tic -- reported as exactly that. 2.5s clears the
# quick end of the measured spread (2.93s was the fastest of three identical
# requests) so a genuinely fast turn stays silent.
THINKING_FILLER_AFTER_S = float(os.getenv("THINKING_FILLER_AFTER_S", "2.5"))
# Rotated, because the model is slow often enough that one fixed phrase is what
# made it grating. A person waiting on a thought does not say the same four
# words every time either.
THINKING_FILLERS = {
    "en": ["One moment.", "Let me think.", "Just a second.", "Hmm, let me see."],
    "hi": ["एक सेकंड।", "रुको, सोचने दो।", "सोच रही हूँ।", "बस एक पल।"],
}
THINKING_FILLERS["hinglish"] = THINKING_FILLERS["hi"]
_thinking_filler_index = 0

def start_thinking_filler(language):
    """Say something if the model has not started answering in time.

    Returns the Event to set as soon as real speech is queued; setting it
    cancels the filler if it has not already gone out. Safe to set more than
    once, so every path that queues speech can just set it."""
    answered = threading.Event()
    if not THINKING_FILLER_ENABLED:
        return answered
    def wait_and_fill():
        global _thinking_filler_index
        if answered.wait(THINKING_FILLER_AFTER_S):
            return          # she started talking in time; say nothing
        if answered.is_set() or stop_playback_event.is_set():
            return
        options = THINKING_FILLERS.get(language, THINKING_FILLERS["en"])
        audio_queue.put(options[_thinking_filler_index % len(options)])
        _thinking_filler_index += 1
    threading.Thread(target=wait_and_fill, daemon=True).start()
    return answered
def ai_loop(ui, headless=False):
    time.sleep(2)
    mic_device = None
    listener = None
    recognizer = ClampedRecognizer()

    if not headless:
        mic_index = detect_microphone_index()
        disable_mic_agc(mic_index)
        set_speaker_volume()
        recognizer.pause_threshold = PAUSE_THRESHOLD_NORMAL
        recognizer.non_speaking_duration = 0.3

        # The VAD owns the capture device outright when it is available: it opens
        # its own PortAudio stream, and a hw: device cannot be opened twice, so
        # HeldMicrophone must not be holding one as well. The blocking path below
        # is built only when there is no VAD to run.
        #
        # From here on the microphone is never idle and never closed. That is
        # what makes the first word of a sentence survive, and it is the only
        # reason there is anything listening while Liza talks.
        listener = VoiceListener(mic_index)
        if listener.available:
            listener.start()
        else:
            # No VAD: fall back to the blocking, energy-threshold path, which is
            # what everything below `else` is for. It is markedly worse -- see
            # VoiceListener's docstring for what it gets wrong -- but a Liza that
            # hears you at close range beats one that does not start.
            why = ("turned off with VAD=0" if webrtcvad is not None
                   else "not installed -- fix with: pip install webrtcvad-wheels")
            print(f"[VAD] Voice activity detection is {why}. Speech detection falls "
                  f"back to the energy threshold, which on this microphone only "
                  f"hears a voice at close range and cannot be interrupted.",
                  flush=True)
            mic_device = HeldMicrophone(lambda: get_microphone_device(mic_index))
            try:
                mic_device.reopen()
            except Exception as exc:
                print(f"[FATAL ERROR] No microphone detected ({exc}).", flush=True)
                ui.set_state("error")
                while True: time.sleep(1)

            print("Calibrating room acoustics...")
            # No `with` here: the stream stays open from now until the process
            # ends. See HeldMicrophone for what re-opening it per listen does to
            # this dongle.
            recognizer.adjust_for_ambient_noise(mic_device.source(), duration=1.5)
            # Left ON, and now clamped on assignment rather than after the fact
            # -- see ClampedRecognizer, which is where the band is actually
            # enforced. Frozen at startup (what this used to be) is why she would
            # go deaf for a whole session: one noisy moment during those 1.5
            # seconds -- a chair scraping, someone in the room -- calibrates the
            # threshold up near the ceiling and NOTHING said afterwards is ever
            # loud enough to open a phrase again until the process is restarted.
            # Dynamic tracking follows the room back down; the clamp is what
            # stops it drifting past either end of the band `--calibrate-mic`
            # measured.
            recognizer.dynamic_energy_threshold = True
            print(f"[MIC] Energy threshold set to {recognizer.energy_threshold:.0f} "
                  f"(allowed {MIC_ENERGY_FLOOR}-{MIC_ENERGY_CEILING}, "
                  f"speech RMS gate {MIN_SPEECH_RMS}).", flush=True)

    chat_history = load_history(active_user_id())
    if not chat_history: chat_history = []
    # Whose history is in memory. Compared against the active profile at the top
    # of every turn so Switch User swaps the conversation as well as the band.
    history_for = active_user_id()
    session_active = False
    silence_counter = 0
    pending_question = pending_language = ""
    opening = ""                # her greeting, until they answer it
    pending_media_kind = None   # set after asking "which song?", see below
    pending_file = None         # (path, name) offered but not yet confirmed
    look_requested = False      # she tagged [ACTION: look]; the question comes round again
    # [started_at, budget_seconds] for the mic read in flight; [0, 0] when none
    # is. The budget is carried alongside the timestamp so the watchdog can hold
    # each read to ITS OWN limits instead of to one worst-case number: a standby
    # wake read is allowed 16s and a RE-TELL recitation 40s, and waiting out the
    # longer of the two on every stall is 25 extra seconds of being deaf.
    listen_started = [0.0, 0.0]
    # True while she is mid-reply, so the pass AFTER the reply ends can report
    # how close anybody came to interrupting it. See the report below.
    was_replying = False
    media_listen_after = 0.0    # earliest next wake-word check during playback

    # RE-TELL: the student's recitation is collected across many turns and marked
    # in one go, so none of this can live inside a single pass of the loop.
    retell_buffer = []          # every chunk they have said since the last verdict
    retell_language = "en"      # language of their last chunk, for acks and the verdict
    retell_silence_from = 0.0   # when the current silence began; 0 = not counting yet
    retell_nudged = False       # the "still listening" reminder has already gone out
    retell_ack_index = 0        # rotates RETELL_ACKS so she does not repeat herself
    retell_verdict_at = 0.0     # when the last verdict was given; see RE_RETELL_FOLLOWUP
    if not headless:
        # With the VAD running there is no blocking read left to time, so what
        # gets watched is the opposite: audio having STOPPED arriving. See
        # VoiceListener.read_state. listen_started still covers the fallback
        # path, where recognizer.listen() is doing the reading.
        def mic_read_state():
            if listener is not None and listener.available:
                return listener.read_state
            return tuple(listen_started)
        # Whichever object owns the device is the one that can put it back.
        start_mic_watchdog(mic_read_state,
                           listener if (listener is not None and listener.available)
                           else mic_device)

    while True:
        # NOTHING TO LISTEN FOR RIGHT NOW.
        #
        # Either a KG student is on the device -- they get the spelling and story
        # screens, which speak through audio_queue on the UI thread and never
        # need the microphone -- or a profile screen is covering the canvas.
        #
        # Parking the whole loop rather than filtering further down is deliberate:
        # it means the mic is never opened and no wake word can be heard, so a
        # pre-reader cannot fall into the open chat flow by accident. The overlay
        # half matters for the same reason -- without it a stray "Hey Liza" during
        # setup would wake her behind a modal screen the child is still using, and
        # she would sit there listening to a room that is not talking to her.
        # Switch User has to change WHO she is talking to, not just how deep she
        # pitches it. Checked here because it is the one point every turn passes
        # through before the prompt is built or the history is read.
        current_user = active_user_id()
        if current_user != history_for:
            save_history(chat_history, history_for)
            chat_history = load_history(current_user)
            history_for = current_user
            forget_language_preference()
            print(f"[PROFILE] Switched to a different student's history "
                  f"({len(chat_history)} messages).", flush=True)

        if kg_holds_microphone(ui):
            session_active = False
            silence_counter = 0
            retell_buffer, retell_silence_from, retell_nudged = [], 0.0, False
            wake_event.clear()
            sleep_event.clear()
            # Anything the PREVIOUS student said in the same breath as the wake
            # word. Held across passes of the loop, so without this it survived
            # the handover and was answered as the child's first question the
            # moment they left the KG screens.
            pending_question = pending_language = ""
            # THE CHILD TAPPED LIZA. Answered before anything else here,
            # because it is the one interruption that cannot fail: no wake word
            # to mishear, no bar to clear, no room acoustics involved. On this
            # device that matters -- barge-in is marginal here, and a five-year-
            # old cannot do anything about a speaker being louder than they are.
            #
            # Any question a screen was waiting for is abandoned first. They
            # have stopped answering it and asked something of their own, and a
            # listen left in flight would take the answer to THIS question and
            # mark it against the old one.
            if kg_ask_event.is_set():
                kg_ask_event.clear()
                kg_ask_cancel.clear()      # a fresh press, not a leftover stop
                kg_cancel_listen()
                interrupt_playback()
                try:
                    asked = kg_capture_utterance(
                        recognizer, mic_device, listener, KG_DOUBT_WAIT_S,
                        KG_DOUBT_PHRASE_S, KG_DOUBT_PAUSE_S,
                        # A second press ends the read where it is waiting.
                        cancel=kg_asking_stopped, label="KG-ASK")
                    if not kg_asking_stopped():
                        kg_handle_doubt(ui, asked, "", recognizer,
                                        mic_device, listener)
                finally:
                    # In a finally because the button is PAINTED as "Listening"
                    # and nothing else puts it back. Losing this on an exception
                    # would leave a child looking at a screen that says she is
                    # listening when she stopped some time ago.
                    kg_ask_cancel.clear()
                    ui_invoke("kg_ask_finished")
                continue

            # Parked, but not deaf: the spelling screen asks the child to SAY the
            # letters, and this is the only thread that may touch the microphone.
            # Nothing else here opens it, so a KG listen cannot race the wake word.
            if kg_serve_listen(recognizer, mic_device, listener):
                continue

            # SHE IS MID-LESSON AND SOMEBODY HAS STARTED TALKING OVER HER.
            #
            # The wake-word branch below only listens in the GAPS between her
            # sentences. That is enough for the alphabet, where she says a
            # letter and waits, and useless for a story: she talks for a minute
            # at a stretch, and a child with a question has nowhere to put it
            # until she has finished. Which is not how a five-year-old asks a
            # question -- they ask it the moment they think of it, over
            # whatever is being said, and if nothing happens they stop asking.
            #
            # So this is the same barge-in the normal conversation path uses,
            # brought to the lesson: measured against her own voice coming back
            # through the microphone rather than against any fixed level, so it
            # moves with the volume and the room. See _track_barge_in.
            #
            # The interrupting words are already in the air when this fires, so
            # they are captured straight away rather than after a "Yes?" -- the
            # frames hold_barge_in() sets aside are picked up by the very next
            # wait_for_utterance. That is what stops the question arriving with
            # its first word missing.
            if (KG_BARGE_IN_ENABLED
                    and BARGE_IN_ENABLED and listener is not None
                    and listener.available
                    and playback_active.is_set() and not kg_listen_waiting()):
                # Her own first syllables are not an interruption of themselves.
                if her_voice_just_started():
                    time.sleep(0.05)
                    continue
                if not listener.barge_in_ready():
                    # Short poll: the point is to react while they are still
                    # talking, not once they have given up.
                    time.sleep(0.05)
                    continue
                print("[BARGE-IN] Interrupted mid-lesson; stopping to listen.",
                      flush=True)
                listener.hold_barge_in()
                interrupt_playback()
                ui_call(lambda: state.ui_instance.set_state("listening"))
                asked = kg_capture_utterance(
                    recognizer, mic_device, listener, KG_DOUBT_WAIT_S,
                    KG_DOUBT_PHRASE_S, KG_DOUBT_PAUSE_S,
                    cancel=kg_listen_waiting, label="KG-BARGE")
                # An empty capture is not a dead end: kg_handle_doubt asks what
                # they wanted and listens again, which is the right answer when
                # the interruption was a cough or the room.
                kg_handle_doubt(ui, asked, "", recognizer, mic_device, listener)
                continue

            # No screen was waiting for anything, so the microphone is free --
            # and that gap is where a child's own question used to go to die.
            # They would ask it out loud and the device never opened the
            # microphone at all: standby is the only place the wake word was
            # ever heard, and a KG screen is precisely what keeps this loop out
            # of standby. So the wake word is served HERE as well, on the same
            # thread, in the gaps where nothing else is listening.
            #
            # Never while she is speaking. The STANDBY comment below records
            # what that costs when it is got wrong: wake-word transcripts of
            # her own story narration, taken off the microphone mid-lesson.
            if (KG_WAKE_WORD_ENABLED and WAKE_WORD_ENABLED
                    and not kg_listen_waiting()
                    and not playback_active.is_set() and audio_queue.empty()):
                listen_started[:] = [time.time(),
                                     WAKE_LISTEN_TIMEOUT_S + WAKE_PHRASE_LIMIT_S]
                try:
                    woke, doubt, doubt_language = listen_for_wake_word(
                        recognizer, mic_device, asleep=False, listener=listener,
                        # Two things end this read early. A screen asking a
                        # question of its own, and HER STARTING TO TALK -- the
                        # guard above is tested once, and the read that follows
                        # runs for up to ten seconds, which is how thirteen of
                        # her own sentences ended up transcribed as somebody
                        # trying to wake her.
                        cancel=lambda: (kg_listen_waiting()
                                        or playback_active.is_set()))
                finally:
                    listen_started[:] = [0.0, 0.0]
                if woke:
                    # announce=False: a wake word is a guess, and in this room a
                    # bad one. If nothing was actually said she says nothing at
                    # all and the lesson carries on, so a false wake costs a
                    # listen nobody hears rather than two spoken sentences.
                    kg_handle_doubt(ui, doubt, doubt_language,
                                    recognizer, mic_device, listener,
                                    announce=False)
                continue
            time.sleep(0.4)
            continue

        # Set when the silence timer expires and the buffered recitation is due
        # to be marked; makes this pass of the loop a verdict rather than a
        # normal question-and-answer turn.
        is_retell_eval = False
        # A question about the verdict just given, answered rather than banked.
        is_retell_followup = False
        # True when phrase_time_limit cut the student off rather than them
        # actually pausing. Only the microphone path can tell.
        phrase_truncated = False
        # The question came from the board's Ask button, not the microphone.
        board_asked = False
        in_retell = ui.current_mode == "RE-TELL"

        # A mode card was tapped. Spoken from this thread, where the microphone
        # is known to be closed -- see TutorUI.set_mode() for why that matters.
        if state.pending_mode_intro:
            intro, state.pending_mode_intro = state.pending_mode_intro, None
            print(f"[MODE] Now in {ui.current_mode} mode.", flush=True)
            interrupt_playback()
            audio_queue.put(intro)
            audio_queue.put("[END_OF_RESPONSE]")
            session_active = True      # a deliberate tap counts as being awake
            silence_counter = 0
            wake_event.clear()         # ...and the tap must not double as a wake
            # Half a recitation marked against the wrong mode helps nobody, so
            # leaving or re-entering RE-TELL throws the buffer away.
            retell_buffer, retell_silence_from, retell_nudged = [], 0.0, False
            in_retell = ui.current_mode == "RE-TELL"

        # used_since_start is left alone: if nobody answers, the standby that
        # follows still asks for the full "Hey Liza", as on any unused device.
        if state.just_greeted:
            opening, state.just_greeted = state.just_greeted, ""
            session_active = True
            silence_counter = 0

        # Something she noticed on the live camera. Dropped when it has gone
        # stale: "you look sad" half a minute late is about another moment.
        if (state.pending_remark and not playback_active.is_set() and audio_queue.empty()):
            (line, mood, noticed_at), state.pending_remark = state.pending_remark, None
            if time.time() - noticed_at < 20 and not in_retell and not sleep_event.is_set():
                print(f"[WATCH] Says: {line}", flush=True)
                ui_call(lambda m=mood: state.ui_instance.set_emotion(m))
                audio_queue.put((line, emotion_delivery(mood)))
                audio_queue.put("[END_OF_RESPONSE]")
                opening = line              # what their next words answer
                session_active = True
                silence_counter = 0
                wake_event.clear()

        # Sleep was tapped. The button itself stopped any speech and media that
        # were playing at the time; all that is left is to drop this loop into
        # standby, where it waits for the wake word or a Speak tap exactly as it
        # does on a normal timeout. Noticed at most one listen() timeout late,
        # because the microphone read below cannot be interrupted from another
        # thread.
        #
        # Silenced AGAIN here, because a tap while she is thinking finds nothing
        # playing to stop: the reply arrives a second later and is spoken to a
        # student who has just put her to sleep. logs/liza.log has one talking
        # for eleven seconds after the tap, until Stop was pressed as well.
        if sleep_event.is_set():
            sleep_event.clear()
            print("[STATE] Sleep requested. Returning to Standby Mode...", flush=True)
            if playback_active.is_set() or not audio_queue.empty():
                interrupt_playback()
            session_active = False
            silence_counter = 0
            pending_question = pending_language = ""
            retell_buffer, retell_silence_from, retell_nudged = [], 0.0, False

        if not headless:

            # --- STANDBY LOOP: waits for screen tap, uses 0% CPU! ---
            if not session_active:

                # Standby reached by the Sleep button looks different from
                # standby reached by a timeout, so the mascot and status say so.
                standby_state = "sleeping" if ui.asleep else "idle"
                # FIX: Thread-safe state update for Tkinter!
                if hasattr(ui, 'root'):
                    ui.root.after(0, lambda s=standby_state: ui.set_state(s))
                else:
                    ui.set_state(standby_state)

                # STANDBY MUST NOT BE A ONE-WAY DOOR.
                #
                # ai_loop is the only thread allowed to touch the microphone, so
                # a KG listen is served from the park branch at the top of this
                # loop and nowhere else. This inner loop had no exit but the wake
                # word -- so once the device dropped into standby with a KG child
                # on it, ai_loop never got back to the top and never served a
                # single KG request. The spelling and test screens then sat on
                # "I'm listening..." for ever, waiting for an answer from a
                # thread that was busy listening for "Hey Liza" instead. And a
                # pre-reader never says "Hey Liza", so nothing ever released it.
                #
                # It is reached on every start, before the first screen has even
                # been routed, which is why it looked intermittent: whether KG
                # worked at all came down to whether ai_loop or the Tk thread got
                # there first. logs/liza.log has the proof either way -- wake-word
                # transcripts of Liza's own story narration, taken off the
                # microphone while a KG story screen was on the display.
                kg_took_the_microphone = False
                # A MODE CARD WAS TAPPED WHILE SHE WAS IN STANDBY.
                #
                # Standby is where the device spends most of its life, so it is
                # where most mode taps land -- and this loop had no exit for one.
                # The intro is only spoken by the handler at the TOP of ai_loop,
                # and nothing here went back there, so tapping a mode did
                # nothing audible until somebody separately woke her, said
                # something, and waited out the whole answer. Which is what
                # "I cannot switch modes" was: the mode HAD changed, silently,
                # with no way to tell from the outside.
                mode_tapped = False

                # The three things that end a standby read early, in one place
                # so the two loops below cannot drift apart. wake_event is the
                # Speak button: without it here the tap was not noticed until
                # the current wake read timed out, up to sixteen seconds later,
                # which is well past the point where anyone decides the button
                # is broken -- the Sleep-then-Speak complaint exactly.
                def standby_interrupted():
                    return bool(wake_event.is_set() or kg_holds_microphone(ui)
                                or state.pending_mode_intro or whiteboard.ask_waiting()
                                or state.pending_remark)

                if WAKE_WORD_ENABLED:
                    print(f"[STATE] In {'Sleep' if ui.asleep else 'Standby'} Mode. "
                          f"Say 'Hey Liza' or tap Speak...", flush=True)
                    # When this stretch of standby began, so the loop below can
                    # tell a pause in a conversation from a device nobody has
                    # touched. See WAKE_COLD_AFTER_S.
                    #
                    # A device that has not been used AT ALL since it started is
                    # cold from the first second, not after two minutes. The
                    # grace period is there to cover a pause inside a session
                    # that is already happening, and at boot there is no such
                    # session -- which is precisely when she was waking herself.
                    standby_since = time.time() if state.used_since_start else 0.0
                    gone_cold = False
                    while not wake_event.is_set():
                        if kg_holds_microphone(ui):
                            kg_took_the_microphone = True
                            break
                        if state.pending_mode_intro:
                            mode_tapped = True
                            break
                        # Ask Liza on the board: a question, and a tap, so no
                        # wake word is wanted.
                        if whiteboard.ask_waiting() or state.pending_remark:
                            break
                        # THE WAKE BAR RISES ON A DEVICE NOBODY IS USING.
                        #
                        # This is the "she wakes up by herself a few minutes
                        # after booting" report. Nothing had gone wrong with the
                        # microphone: standby uses the LOOSE pattern and seeds
                        # Whisper with "Hey Liza.", which is documented two
                        # files away as the one thing guaranteed to make room
                        # noise transcribe as the wake phrase. Awake that is a
                        # fair trade. On a device that was switched on and left,
                        # there is no turn to discard -- she just starts talking
                        # to an empty room.
                        cold = time.time() - standby_since > WAKE_COLD_AFTER_S
                        if cold and not gone_cold:
                            gone_cold = True
                            print("[WAKE] Nobody has used her for a while; "
                                  "listening for the full 'Hey Liza' only.",
                                  flush=True)
                        # Timed like every other read. Standby is where the
                        # device spends most of its life, so a wedge here is the
                        # single most likely one -- and it was the one place the
                        # watchdog could not see, because listen_started was
                        # never stamped on this path.
                        listen_started[:] = [time.time(),
                                             WAKE_LISTEN_TIMEOUT_S + WAKE_PHRASE_LIMIT_S]
                        try:
                            woke, pending_question, pending_language = listen_for_wake_word(
                                recognizer, mic_device, asleep=ui.asleep, listener=listener,
                                # Cold: the sleep pattern and NO seed. Not
                                # asleep=True as well -- that also caps the
                                # whole utterance at six words, and "Hey Liza,
                                # what is a number line" is seven. The two
                                # changes that matter here are the two above.
                                pattern=(RE_WAKE_WORD_ASLEEP if cold else None),
                                seed=(WAKE_SEED_PROMPT_ASLEEP if cold else None),
                                # A screen that opens mid-read, a Speak tap or a
                                # mode tap all get the device back within a frame
                                # or two, instead of after the ten-second window
                                # this read is allowed.
                                cancel=standby_interrupted)
                        finally:
                            listen_started[:] = [0.0, 0.0]
                        if woke:
                            break
                else:
                    print("[STATE] In Standby Mode. Tap the screen to wake up...", flush=True)
                    while not wake_event.is_set():
                        if kg_holds_microphone(ui):
                            kg_took_the_microphone = True
                            break
                        if state.pending_mode_intro:
                            mode_tapped = True
                            break
                        if whiteboard.ask_waiting() or state.pending_remark:
                            break
                        time.sleep(0.1)

                if kg_took_the_microphone:
                    # Straight back to the top, where the park branch serves it.
                    # NOT through the lines below: those declare a session awake
                    # and would have her answering a child who only tapped a tile.
                    print("[STATE] A Kindergarten screen needs the microphone; "
                          "leaving standby.", flush=True)
                    state.used_since_start = True
                    continue

                # `mode_tapped` covers leaving by the checks above; the
                # pending intro is tested again because the OTHER way out is
                # wake_event, and a mode tap sets that too -- the root
                # tap-to-wake binding fires on the same press. Taking that door
                # dropped straight into a fresh listen with the intro still
                # pending, so it was not spoken until that listen had run its
                # course: "it took time until Liza exits the listen stage".
                if mode_tapped or state.pending_mode_intro:
                    # Back to the top, where the intro is spoken. It leaves
                    # session_active False on purpose: the handler up there sets
                    # it, and it is the one that knows a deliberate tap counts
                    # as being awake.
                    print("[STATE] A mode was chosen from standby; "
                          "announcing it.", flush=True)
                    state.used_since_start = True
                    continue

                wake_event.clear()
                sleep_event.clear()
                # Cleared for the wake-word path too, which never goes through
                # TutorUI.wake_up() and would otherwise leave her looking asleep
                # while she answers.
                ui.asleep = False
                session_active = True
                # Somebody is here. The wake bar can come back down for the
                # rest of this run -- see the cold check above.
                state.used_since_start = True
                silence_counter = 0

            # --- LIZA IS SPEAKING: listen for somebody cutting in ---
            # This used to skip the microphone entirely for the whole of every
            # reply, and that is the entire reason she could not be interrupted:
            # there was no code path that listened while she talked, so the only
            # way to stop her was the Stop button. Cheap in CPU, but it makes a
            # conversation strictly half-duplex -- she talks, you wait, you talk,
            # she waits -- which is the thing that does not feel like talking to
            # a person.
            #
            # The microphone is never closed now, so the only question left is
            # when what it hears counts as an interruption rather than as her own
            # voice coming back. VoiceListener._track_barge_in() answers that,
            # continuously, against a reference measured from her own playback.
            if playback_active.is_set() or not audio_queue.empty():
                if not was_replying:
                    was_replying = True
                    # Drained at the START too, so the near-miss reported below
                    # belongs to THIS reply. The detector also measures while a
                    # track plays, and a song's own peaks would otherwise be
                    # logged as somebody trying to interrupt the answer after it.
                    if listener is not None and listener.available:
                        listener.take_calibration()
                # A Speak tap while she is talking means "stop and listen to me"
                # -- the touch equivalent of talking over her. Nothing read
                # wake_event on this path before, so the tap did nothing at all
                # until the reply finished, and then took effect on a stale flag
                # much later; see the standby handover below for the rest of
                # that bug.
                if wake_event.is_set():
                    print("[UI] Speak tapped during the reply; cutting it short.",
                          flush=True)
                    wake_event.clear()
                    interrupt_playback()
                    ui_call(lambda: state.ui_instance.set_state("listening"))
                    session_active = True
                    silence_counter = 0
                    continue
                # Ask Liza tapped on the board while she talks: the page is the
                # question now, and it is collected below once she has stopped.
                if whiteboard.ask_waiting():
                    interrupt_playback()
                    session_active = True
                    silence_counter = 0
                    continue
                if not (BARGE_IN_ENABLED and listener is not None
                        and listener.available and playback_active.is_set()):
                    time.sleep(0.2)
                    continue
                # The student's own last words are still arriving from the
                # sentence that CAUSED this reply. Without this they read as an
                # immediate interruption of it, and she cuts herself off before
                # finishing a word.
                if her_voice_just_started():
                    time.sleep(0.05)
                    continue
                if not listener.barge_in_ready():
                    # Short poll: the whole point is to react while they are
                    # still speaking, not after the sentence they interrupted.
                    time.sleep(0.05)
                    continue
                # A person stops talking the moment they are interrupted and
                # works out what was said afterwards. So does she: the reply is
                # cut here, and the interrupting phrase is captured and answered
                # on the next pass like any other turn.
                print("[BARGE-IN] Student spoke over the reply; stopping.", flush=True)
                listener.hold_barge_in()
                # Kept in case it was NOT the student -- see resume_cut_reply.
                remember_cut_reply()
                interrupt_playback()
                ui_call(lambda: state.ui_instance.set_state("listening"))
                session_active = True
                silence_counter = 0
                continue

            # SHE HAS JUST FINISHED A REPLY NOBODY MANAGED TO INTERRUPT.
            #
            # Barge-in cannot be tuned by reasoning about it -- the bar depends
            # on the speaker volume, the distance from the speaker to the
            # microphone, and the room -- and the only tool for it was
            # `--calibrate-barge-in`, which needs somebody standing there
            # talking over her on purpose. So this measures the same thing
            # PASSIVELY, out of ordinary use: the detector already records the
            # loudest thing it heard as a fraction of the bar it was judged
            # against, and that fraction is exactly the number BARGE_IN_MARGIN
            # should have been.
            #
            # Only printed when somebody clearly spoke and clearly failed. A
            # quiet room reports nothing, so this cannot become noise in the log
            # -- and when a student says "I talked over her and she carried on",
            # the answer is already written down.
            if was_replying:
                was_replying = False
                if listener is not None and listener.available:
                    peak, over_ms = listener.take_calibration()
                    if peak >= BARGE_IN_NEAR_MISS:
                        # peak is a fraction OF THE BAR, and the bar is the echo
                        # times the margin -- so the margin that voice actually
                        # reached is the two multiplied. Anything under it would
                        # have let the interruption through. See the same sum in
                        # calibrate_barge_in, and the note there about it having
                        # been written the other way up.
                        reached = BARGE_IN_MARGIN * peak
                        print(f"[BARGE-IN] Nobody got through that reply. The "
                              f"loudest voice reached {peak:.2f}x the bar for "
                              f"{over_ms:.0f}ms. BARGE_IN_MARGIN is "
                              f"{BARGE_IN_MARGIN}; it would have to be under "
                              f"{reached:.2f} to let that in.", flush=True)

            # --- MEDIA PLAYING: the wake word is the only way in ---
            # Full transcription here would answer the song: lyrics and dialogue
            # come back through this microphone as commands. So while a track is
            # audible she listens for the wake word only, and the threshold is
            # pinned to the ceiling meanwhile so the music itself does not keep
            # opening phrases and paying for STT.
            if media_active.is_set() and not media_is_paused():
                # A Speak tap outranks the music. This branch used to ignore
                # wake_event entirely, which is what made a player impossible to
                # escape: session_active stays True while media runs, so the
                # standby block above never gets a look in, and nothing down
                # here read the event either. Tapping Speak therefore did
                # NOTHING for as long as mpv was alive -- and mpv stays alive
                # when it is merely paused, so pausing the track and then asking
                # to talk left her permanently unreachable. Reported exactly
                # that way: "even after I manually pause the audio it not goes
                # to listen state, I tap tap-to-speak but still not listening."
                if wake_event.is_set() or whiteboard.ask_waiting():
                    print("[UI] Speak tapped during playback; stopping media.", flush=True)
                    wake_event.clear()
                    stop_media_playback()
                    session_active = True
                    silence_counter = 0
                    continue
                # Sleep already stops the player itself, but if the tap landed
                # mid-read the top of the loop needs to act on it, not this.
                if sleep_event.is_set() or state.pending_mode_intro:
                    stop_media_playback()
                    continue
                if not MEDIA_BARGE_IN:
                    time.sleep(0.2)
                    continue
                # Nothing listens into the first moments of a track, by either
                # route. This is the guard that was missing: without it the
                # video's own soundtrack triggered a wake check on itself and
                # closed the file a second after it opened. See
                # MEDIA_START_GRACE_S.
                if time.time() - state.media_started_at < MEDIA_START_GRACE_S:
                    time.sleep(0.1)
                    continue

                ducked = False
                # Set when the VAD thinks a person spoke over the track, as
                # opposed to the timer simply coming round again.
                suspected = False
                # Which matcher this check gets, and why it matters more here
                # than anywhere else: see RE_WAKE_WORD_OVER_MEDIA. The loose one
                # is only safe once the level margin has proved a person spoke.
                over_media_pattern = RE_WAKE_WORD_OVER_MEDIA
                # The margin test is a FAST PATH over the periodic check below,
                # never a replacement for it. Making it the only way in -- what
                # this did first -- meant a loud track locked the student out
                # completely: the bar was 1.8x the level of whatever is playing,
                # and over a loud video a normal voice simply never clears it.
                # Reported as "I said 'hey Liza close the current file' and it
                # didn't listen", which is exactly right; there was no longer any
                # path that could hear it.
                #
                # So: clear the bar and she reacts instantly, at the cost of one
                # Whisper call. Fail to clear it and the timer below still gets
                # her there, the way it always did.
                #
                # The bar over media is MEDIA_BARGE_IN_MARGIN now, well below the
                # 1.8 that caused the lockout, precisely because this path is the
                # cheap one to be wrong on: it ducks the track for a moment and
                # buys one wake-word check, and the wake word itself is the real
                # test. That is what makes this the normal way in rather than the
                # lucky one, and the poll below the backstop rather than the
                # thing every "Hey Liza, stop" had to wait for.
                if (listener is not None and listener.available
                        and listener.barge_in_ready()):
                    listener.hold_barge_in()
                    # A voice clearly louder than the track IS the evidence the
                    # strict pattern exists to demand, so this path can go back
                    # to the loose one -- which is what keeps a bare "Liza, stop"
                    # working for anyone who speaks up over their own video.
                    over_media_pattern = RE_WAKE_WORD
                    # Duck the track the INSTANT somebody speaks over it, rather
                    # than after what they said has been transcribed. Stopping
                    # used to wait out the rest of their sentence, the
                    # end-of-speech pause AND a Whisper round trip: measured on
                    # this device, about 2.6 seconds after the student stopped
                    # talking, with the track playing at full volume through all
                    # of it. That is the delay in "stop the video" -- not the
                    # stopping, which is instant, but everything queued in front
                    # of it.
                    #
                    # TURNED DOWN, NOT PAUSED, and that distinction is the
                    # whole difference between this being usable and not.
                    # Pausing here was reversible but not SUBTLE: at the margin
                    # this path now arms at, a loud moment in the track itself
                    # trips it, so a song or a video stopped dead and restarted
                    # every few seconds all the way through -- reported exactly
                    # that way. A dip to 15% costs nothing when it is wrong and
                    # still hands Whisper a clip recorded into a nearly quiet
                    # room, which is the whole point of doing it here. The track
                    # is only really PAUSED once a wake word is confirmed below.
                    print("[MEDIA] A voice may be over the track; listening for the wake word"
                          + (" with it turned down." if MEDIA_DUCK_ON_SUSPICION
                             else " (volume left alone)."), flush=True)
                    suspected = True
                elif time.time() < media_listen_after:
                    # Poll fast when the VAD can arm the path above, so a voice
                    # that DOES clear the bar is noticed at once.
                    time.sleep(0.05 if (listener is not None and listener.available)
                               else 0.2)
                    continue
                # Falling through here is the periodic check: it listens OVER the
                # track, which costs a Whisper call on a clip that is usually
                # just the track itself, and is why MEDIA_BARGE_IN_COOLDOWN_S
                # exists. Not ducked, because pausing the video every few seconds
                # to check whether anybody spoke would be worse than the problem.
                saved_threshold = recognizer.energy_threshold
                recognizer.dynamic_energy_threshold = False
                recognizer.energy_threshold = MIC_ENERGY_CEILING
                listen_started[:] = [time.time(),
                                     MEDIA_WAKE_TIMEOUT_S + MEDIA_WAKE_PHRASE_S]
                # ONLY WHEN SOMEBODY PROBABLY SPOKE. The other way into this
                # listen is the blind timer below, which runs whether or not
                # anyone is there -- ducking for that one turned a quiet song
                # into a song with a hole in it every few seconds, all the way
                # through, for nobody. It goes back to listening OVER the track:
                # worse odds on a clean transcription, but it is only the
                # backstop now, and the path above is the one that carries a
                # real voice.
                # Only when asked to: see MEDIA_DUCK_ON_SUSPICION. The volume is not
                # touched until a wake word is actually confirmed.
                ducked_volume = (media_duck_volume()
                                 if suspected and MEDIA_DUCK_ON_SUSPICION else None)
                try:
                    # NOT the strict from-sleep pattern. That one requires a
                    # greeting before the name, so "Liza, stop" -- which is what
                    # people actually say to something that is already talking --
                    # was ignored for the whole length of the track. A song
                    # saying the bare name and costing the student a stopped
                    # track is a far cheaper mistake than a stop command that
                    # cannot be given at all.
                    woke, spoken, spoken_language = listen_for_wake_word(
                        recognizer, mic_device, asleep=False, listener=listener,
                        pattern=over_media_pattern,
                        # SHORT, because the track is turned down for exactly as
                        # long as this takes. The normal window is 10s of waiting
                        # plus a 6s phrase, and ducking for sixteen seconds at a
                        # time is not a dip -- it is the song going quiet, over
                        # and over, which is what "it plays and pauses and plays
                        # again" was. Nobody needs ten seconds to start saying
                        # "Hey Liza"; if they have not begun in two, they were
                        # not talking to her.
                        timeout=MEDIA_WAKE_TIMEOUT_S,
                        phrase_limit=MEDIA_WAKE_PHRASE_S,
                        # No seed prompt here. WAKE_SEED_PROMPT is literally
                        # "Hey Liza. हे लीज़ा।", and priming Whisper with it is
                        # what taught it to produce exactly that from a song --
                        # every false wake in the logs was the seed coming back.
                        # The name is spelled many ways without it, which the
                        # patterns already cover.
                        seed="")
                finally:
                    listen_started[:] = [0.0, 0.0]
                    recognizer.dynamic_energy_threshold = True
                    recognizer.energy_threshold = saved_threshold
                    # Before anything below decides to pause or resume, so the
                    # track never comes back at 15% and stays there.
                    media_restore_volume(ducked_volume)
                    # A voice-triggered check gets to try again almost at once;
                    # see MEDIA_RETRY_COOLDOWN_S. The blind timer waits its turn.
                    media_listen_after = time.time() + (
                        MEDIA_RETRY_COOLDOWN_S if suspected
                        else MEDIA_BARGE_IN_COOLDOWN_S)
                if not woke:
                    # Not for her: put the track back where it was.
                    if ducked:
                        media_set_pause(False)
                    continue


                # A wake word heard over a track PAUSES it. It does not stop it.
                #
                # Stopping was unrecoverable, and the thing being stopped was
                # usually a hallucination: Whisper handed back "हे लीज़ा। हे
                # लीज़ा। हे लीज़ा।" off a song and the track died seconds after
                # it started, with the student having said nothing at all.
                # Reported exactly that way.
                #
                # Pausing makes being wrong cheap. She holds the track, listens
                # for what the wake word was FOR, and if nothing follows she
                # puts it back on. A false wake now costs a few seconds of
                # silence instead of the song.
                if not ducked:
                    ducked = media_set_pause(True)
                wake_event.clear()

                if not spoken:
                    # Woken with no command attached: hold the track and ask.
                    ui.set_state("listening")
                    print("[MEDIA] Woken over playback; paused, waiting for a "
                          "command.", flush=True)
                    spoken, spoken_language = listen_for_media_command(
                        recognizer, mic_device, listener)

                if not spoken:
                    print("[MEDIA] Nothing followed the wake word; resuming.",
                          flush=True)
                    if ducked:
                        media_set_pause(False)
                    media_listen_after = time.time() + MEDIA_RETRY_COOLDOWN_S
                    continue

                print(f"[MEDIA] Command after wake: {spoken!r}", flush=True)
                stop_media_playback()
                session_active = True
                silence_counter = 0
                # "Hey Liza, stop the music" is already done -- say so and stop
                # there. Anything else ("Hey Liza, open my notes") is a real
                # request, and the top of the loop answers it on the next pass.
                if RE_STOP_MEDIA_PHRASE.match(spoken):
                    ack_language = detect_user_language(spoken, spoken_language)
                    audio_queue.put(MEDIA_STOPPED_ACKS.get(ack_language,
                                                           MEDIA_STOPPED_ACKS["en"]))
                    audio_queue.put("[END_OF_RESPONSE]")
                else:
                    pending_question, pending_language = spoken, spoken_language
                continue

            # THE BOARD'S ASK BUTTON. The question was left by the Tk thread
            # (whiteboard.ask) and is answered like one said in the same breath
            # as the wake word: no listen, straight to the answer. wake_event is
            # cleared with it -- left set, the next reply would read it as a
            # Speak tap and cut itself off.
            if not pending_question:
                asked = whiteboard.take_ask()
                if asked:
                    pending_question, pending_language = asked[0], ""
                    board_asked = asked[2] == "board"
                    wake_event.clear()
                    print("[BOARD] Ask Liza: answering about the page." if board_asked
                          else "[GEOMETRY] Ask Liza: answering about what was picked.",
                          flush=True)

            if pending_question:
                # Said in the same breath as the wake word, so skip straight to answering.
                text, stt_language = pending_question, pending_language
                pending_question = pending_language = ""
                silence_counter = 0
                print(f"[TRANSCRIPT] {text}", flush=True)
                ui_call(lambda t=text: state.ui_instance.set_transcript(t, "user"))
            else:
                # The ALSA buffer keeps playing briefly after playback_active
                # clears; opening the mic immediately records Liza's own tail.
                #
                # Skipped when an interruption is already in hand: she has just
                # been cut off mid-sentence, so there is no tail worth waiting
                # out, and the student is still talking.
                carrying = listener is not None and listener.has_carry()
                if not carrying:
                    settle = MIC_SETTLE_SEC - (time.time() - state.last_spoken_at)
                    if settle > 0:
                        time.sleep(settle)

                # Waiting costs no audio any more -- the reader thread buffers
                # straight through it -- but the pre-roll must not reach back
                # past the moment she stopped speaking, or her own tail becomes
                # the opening of the student's sentence. Capping it at the time
                # since she stopped is what keeps both properties at once: the
                # student's first word is recovered, hers is not.
                preroll_ms = min(float(VAD_PREROLL_MS),
                                 max(0.0, (time.time() - state.last_spoken_at) * 1000.0))

                # A wake request is satisfied BY BEING HERE, so it is consumed
                # here, and this is the fix for "it goes idle and immediately
                # starts listening again".
                #
                # wake_event is set by every stray tap on the panel
                # (TutorUI.tap_to_wake), and while a session was already active
                # nothing consumed it -- the only readers were the standby loop
                # and the media branch. So one tap during a normal conversation
                # left the flag set, and it sat there through the whole session.
                # Thirty seconds of quiet later the loop dropped to standby,
                # the standby loop tested `while not wake_event.is_set()`, found
                # the flag from minutes earlier, and woke straight back up
                # without anybody saying the wake word. The device showed idle
                # for one frame and went back to listening, over and over.
                #
                # Clearing it costs nothing real: she is listening at this exact
                # moment, which is the entire thing the tap was asking for.
                wake_event.clear()

                ui.set_state("listening")
                print("[STATE] Listening for speech...", flush=True)

                # A question ends and she should answer; a recitation pauses to
                # think and must not be cut off. Set per turn because the mode
                # can change under us between two passes of this loop.
                recognizer.pause_threshold = (PAUSE_THRESHOLD_RETELL if in_retell
                                              else PAUSE_THRESHOLD_NORMAL)

                # The RE-TELL silence clock starts HERE, not when the student
                # stopped talking: everything in between -- transcription, the
                # acknowledgement, the speaker draining -- is Liza holding the
                # floor, and counting that as the student going quiet would fire
                # the reminder before they ever got a chance to continue.
                if in_retell and retell_buffer and not retell_silence_from:
                    retell_silence_from = time.time()

                # listen() blocks, so the 5s/10s thresholds can only be checked
                # when it returns. Wait out the WHOLE remaining time to the next
                # deadline in a single call rather than polling towards it: that
                # lands exactly on the threshold AND opens the capture device
                # twice per silence spell instead of five or six times. See
                # RETELL_MIN_LISTEN_S for why the open count is what matters.
                if in_retell and retell_buffer:
                    due = RETELL_EVALUATE_AFTER_S if retell_nudged else RETELL_NUDGE_AFTER_S
                    remaining = due - (time.time() - retell_silence_from)
                    listen_timeout = max(RETELL_MIN_LISTEN_S, remaining)
                    phrase_limit = RETELL_PHRASE_LIMIT_S
                elif in_retell:
                    listen_timeout, phrase_limit = IDLE_LISTEN_TIMEOUT_S, RETELL_PHRASE_LIMIT_S
                else:
                    listen_timeout, phrase_limit = IDLE_LISTEN_TIMEOUT_S, 25

                # Acquired BEFORE the timing stamp and outside the with-block,
                # because this is the one place a device failure could kill the
                # whole loop: __enter__ raising here took the ai_loop thread down
                # with it, and a dead ai_loop looks exactly like a working one --
                # Tk keeps animating on its own thread while nothing listens ever
                # again. A microphone that cannot be opened is a reason to wait
                # and try again, never a reason to stop being an assistant.
                endpointed = listener is not None and listener.available
                if not endpointed:
                    try:
                        mic_device.source()
                    except Exception as exc:
                        print(f"[MIC] {exc}; waiting for the device to come back.",
                              flush=True)
                        ui.set_state("error")
                        time.sleep(2)
                        continue

                listen_started[:] = [time.time(), listen_timeout + phrase_limit]
                # Already open, and stays open on the way out; see HeldMicrophone.
                # Nothing to enter at all on the VAD path: it holds its own
                # stream, and there is no HeldMicrophone in that case to enter.
                with (contextlib.nullcontext() if endpointed else mic_device) as source:
                    try:
                        if endpointed:
                            audio = listener.wait_for_utterance(
                                listen_timeout, phrase_limit,
                                recognizer.pause_threshold,
                                preroll_ms=preroll_ms,
                                # SWITCHING TO A KINDERGARTEN CHILD ENDS THIS READ.
                                #
                                # This is the one read in the loop that had no
                                # cancel, and it is allowed up to
                                # IDLE_LISTEN_TIMEOUT_S + 25s. So handing the
                                # device over mid-read left ai_loop finishing a
                                # listen begun for the previous student, then
                                # transcribing it, asking the model about it and
                                # speaking the answer -- over the top of a
                                # five-year-old's home screen, which is the whole
                                # thing the KG routing exists to prevent. The
                                # park branch at the top of the loop cannot help
                                # while this call is blocked; it has to be told
                                # to come back.
                                #
                                # A MODE TAP AND A SLEEP TAP END IT TOO. Both
                                # were already thrown away once this read
                                # returned -- see the check below -- but the
                                # read is allowed IDLE_LISTEN_TIMEOUT_S + 25s,
                                # so "switch to the mode you are in now" meant
                                # standing in front of the device waiting for
                                # her to stop listening first. They are
                                # deliberate instructions; they should not queue
                                # behind a silence.
                                cancel=lambda: (kg_holds_microphone(ui)
                                                or sleep_event.is_set()
                                                or bool(state.pending_mode_intro)
                                                or whiteboard.ask_waiting()),
                                give_way=lambda: bool(state.pending_remark))
                            if audio is None:
                                # Raised rather than returned so that everything
                                # below -- the RE-TELL nudge clock, the standby
                                # countdown -- keeps working off one silence
                                # signal instead of two that can drift apart.
                                raise sr.WaitTimeoutError()
                        else:
                            audio = recognizer.listen(source, timeout=listen_timeout,
                                                      phrase_time_limit=phrase_limit)
                        listen_started[:] = [0.0, 0.0]
                        clamp_energy(recognizer)

                        # A Sleep or mode tap that landed while this read was
                        # blocked. Both are deliberate instructions and outrank
                        # whatever was just captured, so the audio is thrown
                        # away and the top of the loop acts on the tap now.
                        #
                        # This read is the only place ai_loop spends real time,
                        # and PyAudio's blocking C call cannot be interrupted
                        # from the Tk thread -- so without this check a tap had
                        # to wait out not just the read but the whole transcribe
                        # -> answer -> speak cycle that follows it. That is why
                        # a second mode tap looked like it did nothing until
                        # Stop was pressed: Stop ended the reply early, which
                        # let the loop reach the pending intro.
                        if (sleep_event.is_set() or state.pending_mode_intro
                                or kg_holds_microphone(ui)):
                            state.cut_reply = None
                            continue

                        heard_seconds = audio_seconds(audio)
                        # When this audio was CAPTURED, which is the only instant
                        # the echo guard below can fairly be measured against.
                        # Reading the clock down there instead dates the audio to
                        # the moment transcription FINISHED, and everything in
                        # between is charged to it: the trailing pause_threshold
                        # that ends the phrase, plus a Groq round trip that costs
                        # a second or two on a Pi over home wifi. That reliably
                        # overshoots ECHO_GUARD_SEC, so the guard was being
                        # skipped for bleed captured well inside its window --
                        # Liza's own "आपका पढ़ाई सहायक।" came back 0.4s after the
                        # speaker stopped and was answered as a student question.
                        speech_started_at = time.time() - heard_seconds
                        # A door, a cough, a chair. Whisper would answer it with
                        # an invented sentence, which then gets replied to as if
                        # the student had spoken.
                        if not is_probably_speech(audio, "STT", endpointed):
                            resume_cut_reply("a noise")
                            continue
                        # Flipped here, not after transcribe()+media-detection below:
                        # the mic has already closed (recognizer.listen() returned), so
                        # from the student's perspective the phrase is over, but the UI
                        # used to keep showing "listening" through the whole STT round
                        # trip to Groq -- a second or two on a Pi over home wifi -- which
                        # read as a stuck/slow transition into "thinking".
                        ui.set_state("thinking")
                        wav_data = audio.get_wav_data(convert_rate=16000, convert_width=2)
                        silence_counter = 0 # Reset silence timer when sound is heard
                        # phrase_time_limit cuts a long recitation off mid-sentence.
                        # Detected here so RE-TELL can skip its acknowledgement and
                        # get straight back to listening instead of interrupting a
                        # student who never actually paused.
                        phrase_truncated = heard_seconds >= phrase_limit - 0.5
                    
                        # Her last reply is ADDED to the subject vocabulary, not
                        # substituted for it. Replacing it (what this used to do)
                        # meant the science words in STT_SEED_PROMPT biased only
                        # the very first utterance of a session and were gone for
                        # every turn after it -- which is precisely when a student
                        # is deep enough in a topic to be saying words like
                        # "mitochondria". Both fit inside Whisper's prompt window.
                        dynamic_stt_prompt = STT_SEED_PROMPT
                        for msg in reversed(chat_history):
                            if msg["role"] == "assistant":
                                clean_prompt_text = re.sub(r'EMOTION:\s*\[?[a-zA-Z]+\]?', '', msg["content"])
                                clean_prompt_text = clean_prompt_text.replace('ANSWER:', '').strip()
                                # Never prime Whisper with a script it should not be producing,
                                # otherwise one Urdu reply drags every later turn into Urdu too.
                                if not RE_UNREADABLE_SCRIPT.search(clean_prompt_text):
                                    # Word count is the wrong budget: the cap is
                                    # in CHARACTERS, and 40 words of Devanagari
                                    # is far longer than 40 words of English.
                                    # Take as many trailing words as actually
                                    # fit, so the seed is never the part that
                                    # gets cut.
                                    room = (STT_PROMPT_MAX_CHARS
                                            - stt_prompt_size(STT_SEED_PROMPT) - 1)
                                    words, recent = clean_prompt_text.split()[-40:], ""
                                    while words:
                                        candidate = " ".join(words)
                                        if stt_prompt_size(candidate) <= room:
                                            recent = candidate
                                            break
                                        words.pop(0)
                                    if recent:
                                        dynamic_stt_prompt = f"{STT_SEED_PROMPT} {recent}"
                                break

                        # Asked for English: read the audio AS English, which
                        # is the one thing that stops an Indian accent coming
                        # back spelled in Devanagari. Hindi speech is then
                        # translated, which is what was asked for anyway -- and
                        # "हिंदी में बात करो" still arrives as "talk in Hindi".
                        # verify_prompt on every reading here: see
                        # prompt_read_back for what she was answering without it.
                        text, stt_language = transcribe(
                            wav_data, dynamic_stt_prompt,
                            language="en" if language_preference() == "en" else None,
                            verify_prompt=True)

                        # Whisper wandered off to a language this device does not
                        # speak. Re-read the same audio with the language pinned
                        # rather than trusting the first pass: the student said
                        # something in Hindi or English, so a Spanish or French
                        # reading of it is wrong by definition. Devanagari in the
                        # text means the sounds really were Hindi, so that is the
                        # one worth forcing; otherwise fall back to English.
                        home = home_language()
                        if text and (stt_language or "").strip().lower() not in (
                                STT_ALLOWED_LANGUAGES | languages.whisper_names(home)):
                            print(f"[STT] Heard '{stt_language}', which this device does not "
                                  f"speak; reading it as English and as Hindi...", flush=True)
                            text, stt_language = transcribe_either(
                                wav_data, STT_SEED_PROMPT, verify_prompt=True,
                                languages=tuple(dict.fromkeys(("en", "hi", home))))

                        # Hindi heard as Urdu (or any other Indic script): re-read the same audio
                        # forced to Hindi so we get Devanagari the voice can actually speak.
                        if (RE_UNREADABLE_SCRIPT.search(text)
                                and not languages.script_re(home).search(text)):
                            print(f"[STT] Heard '{stt_language}' in an unreadable script, re-reading as Hindi...", flush=True)
                            text, stt_language = transcribe(wav_data, STT_SEED_PROMPT, language="hi",
                                                            verify_prompt=True)

                        # English that came back spelled in Hindi letters. See
                        # ENGLISH_IN_DEVANAGARI. Not when Hindi was asked for.
                        if (language_preference() != "hi"
                                and looks_like_english_in_devanagari(text)):
                            print(f"[STT] English in Hindi letters ({text!r}); "
                                  f"re-reading as English...", flush=True)
                            english, english_language = transcribe(
                                wav_data, dynamic_stt_prompt, language="en",
                                verify_prompt=True)
                            if english:
                                text, stt_language = english, english_language

                        lower_text = text.lower().strip()

                        if lower_text in HALLUCINATIONS or RE_HALLUCINATION.search(lower_text):
                            text = ""

                        # --- ACOUSTIC ECHO CANCELLATION & INTERRUPTION ---
                        # Matched on a VERBATIM RUN of her words rather than on
                        # how much vocabulary the two share; see
                        # echo_run_length() for what the shared-vocabulary test
                        # was doing to follow-up questions.
                        # Compared against what Liza actually said, including
                        # mode intros, rather than current_ai_response, which
                        # only ever held LLM answers -- but only the response
                        # that could still be coming out of the speaker. See
                        # state.spoken_responses. And for a short window AFTER
                        # playback as well as during it -- the speaker is still
                        # draining then.
                        # Dated from when the microphone heard it, not from now.
                        # A negative gap means the capture began while she was
                        # still talking, which is echo or a barge-in either way.
                        speaking_recently = (playback_active.is_set()
                                             or (speech_started_at - state.last_spoken_at) < ECHO_GUARD_SEC)
                        if speaking_recently and text:
                            user_words = echo_words(lower_text)

                            if user_words:
                                if sounds_like_echo(lower_text, state.spoken_around(
                                        speech_started_at, ECHO_GUARD_SEC)):
                                    print(f"[ECHO DETECTED] Ignoring speaker bleed: {text}", flush=True)
                                    resume_cut_reply("her own voice")
                                    continue

                                # "STOP" IS AN INSTRUCTION, NOT THE NEXT QUESTION.
                                #
                                # Nothing read it as one before: barge-in cut the
                                # reply, the interrupting words were captured, and
                                # then they were ANSWERED -- so being told to stop
                                # bought silence only for as long as it took to
                                # think of something to say about the word "stop",
                                # and then she started talking again. Which is not
                                # a device that stops, from the one seat that
                                # matters.
                                #
                                # Only in here, where she is known to be speaking
                                # or to have just stopped: with nothing playing,
                                # "stop" is a word in a sentence like any other.
                                if RE_STOP_TALKING.match(lower_text):
                                    print(f"[STOP] Told to stop: {text!r}", flush=True)
                                    state.cut_reply = None
                                    interrupt_playback()
                                    ui_call(lambda: state.ui_instance.set_state("idle"))
                                    # Awake and listening, not answering. Saying
                                    # anything here -- even "okay" -- is her
                                    # talking again, which is the thing being
                                    # asked to end.
                                    session_active = True
                                    silence_counter = 0
                                    retell_buffer, retell_silence_from, retell_nudged = [], 0.0, False
                                    continue

                                # Only a genuine barge-in needs interrupting. If
                                # she has already finished, this is simply the
                                # student's next turn.
                                if playback_active.is_set():
                                    print(f"[INTERRUPT DETECTED] User said: {text}", flush=True)
                                    interrupt_playback()
                    
                        # A student who was still mid-question when the pause
                        # threshold fired gets the rest of their sentence back.
                        # Deliberately AFTER the echo guard: the first chunk has
                        # already been shown to be theirs rather than her own
                        # voice bleeding back, so there is nothing to extend on
                        # a turn that was never real. Never in RE-TELL, which
                        # already holds the floor open on its own clock.
                        if (text and not in_retell and not playback_active.is_set()
                                and looks_unfinished(text, phrase_truncated)):
                            # Back to "listening" for the extra window, so the
                            # screen is not claiming to be thinking about an
                            # answer while it is in fact still waiting on them.
                            ui.set_state("listening")
                            ui_call(lambda t=text: state.ui_instance.set_transcript(t, "user"))
                            # Re-armed for the fallback path, where a blocking
                            # recognizer.listen() is about to run again and the
                            # watchdog has nothing else to watch. On the VAD path
                            # listener.read_state covers it either way.
                            listen_started[:] = [
                                time.time(),
                                CONTINUATION_MAX_ROUNDS
                                * (CONTINUATION_WAIT_S + phrase_limit)]
                            text = capture_continuation(
                                listener, recognizer, source, endpointed,
                                recognizer.pause_threshold, phrase_limit,
                                dynamic_stt_prompt, text, phrase_truncated)
                            listen_started[:] = [0.0, 0.0]
                            ui.set_state("thinking")

                        print(f"[TRANSCRIPT] {text if text else '[empty]'}", flush=True)
                        if text:
                            # A real interruption: the cut reply stays cut.
                            state.cut_reply = None
                            ui_call(lambda t=text: state.ui_instance.set_transcript(t, "user"))
                        if not text:
                            resume_cut_reply("a sound with no words in it")
                            continue

                    except sr.WaitTimeoutError:
                        listen_started[:] = [0.0, 0.0]
                        clamp_energy(recognizer)
                        if resume_cut_reply("silence"):
                            continue
                        if playback_active.is_set() or not audio_queue.empty():
                            continue
                        # A cancelled read, not a silent room. Straight back to
                        # the top, where the tap that cancelled it is acted on,
                        # and before the RE-TELL clock below reads the same
                        # return as the student having stopped talking.
                        if (kg_holds_microphone(ui) or sleep_event.is_set()
                                or state.pending_mode_intro or whiteboard.ask_waiting()
                                or state.pending_remark):
                            continue

                        # --- RE-TELL: the examiner is holding the floor open ---
                        if in_retell and retell_buffer:
                            quiet_for = time.time() - retell_silence_from

                            if quiet_for >= RETELL_EVALUATE_AFTER_S:
                                # They have finished. Mark everything they said.
                                text = " ".join(retell_buffer)
                                stt_language = retell_language
                                is_retell_eval = True
                                print(f"[RE-TELL] {quiet_for:.0f}s of silence; "
                                      f"evaluating {len(retell_buffer)} chunk(s).", flush=True)
                                # Falls through to the LLM path below rather than
                                # continuing, so the verdict reuses the ordinary
                                # streaming, language and TTS machinery.

                            elif quiet_for >= RETELL_NUDGE_AFTER_S and not retell_nudged:
                                retell_nudged = True
                                nudge = RETELL_NUDGES.get(retell_language, RETELL_NUDGES["en"])
                                print(f"[RE-TELL] {quiet_for:.0f}s of silence; nudging.", flush=True)
                                audio_queue.put(nudge)
                                audio_queue.put("[END_OF_RESPONSE]")
                                # retell_silence_from is deliberately NOT reset:
                                # the verdict is due 10s into this silence, not
                                # 10s after the reminder.
                                continue
                            else:
                                continue
                        else:
                            silence_counter += 1
                            # Never with the camera on: that is a call, and a
                            # friend does not hang up because it went quiet.
                            if silence_counter >= STANDBY_AFTER_TIMEOUTS and not camera.live():
                                print(f"[STATE] No interaction for ~{STANDBY_AFTER_TIMEOUTS * IDLE_LISTEN_TIMEOUT_S}s. "
                                      f"Returning to Standby Mode...", flush=True)
                                session_active = False
                                silence_counter = 0
                            continue
                    except Exception as e:
                        listen_started[:] = [0.0, 0.0]
                        print(f"[STT Error] {e}", flush=True)
                        continue
        else:
            ui.set_state("idle")
            if pending_question:
                # Sent round again by [ACTION: look]; nothing else sets this
                # without a microphone.
                text, stt_language = pending_question, pending_language
                pending_question = pending_language = ""
            else:
                try: text = input().strip()
                except EOFError: break
                if not text: continue
                if text.lower() in ("exit", "quit"): break
                stt_language = ""
            stop_playback_event.clear()

        # --- "GO TO SLEEP" ---
        #
        # First of everything that reads `text`, and deliberately so. Sleeping is
        # the one request that must work from wherever the conversation has got
        # to, and every branch below this claims the sentence for something else:
        # in RE-TELL it would be banked as part of the recitation and marked, in
        # TUTOR it would be answered as a question about sleep.
        #
        # RE-TELL is where this was missed, because it is the mode where the
        # student is across the room reciting and never touches the device -- so
        # the Sleep button, which was the only way, meant walking over to it.
        #
        # Never on a verdict: `text` is then the whole recitation, and although
        # RE_SLEEP_PHRASE is anchored and could not match one, a student whose
        # entire answer was the word "sleep" should be marked, not obeyed.
        if text and not is_retell_eval and is_sleep_request(text):
            print(f"[STATE] Asked out loud to sleep: {text!r}", flush=True)
            if retell_buffer:
                # Said so rather than done quietly. Being asked to sleep ends the
                # session, and a recitation that was going to be marked is not.
                print(f"[RE-TELL] {len(retell_buffer)} chunk(s) were waiting to "
                      f"be marked and are dropped; say \"how did I do\" first "
                      f"to be marked before sleeping.", flush=True)
            interrupt_playback()
            if media_active.is_set():
                stop_media_playback()
            ack_language = detect_user_language(text, stt_language)
            audio_queue.put(SLEEP_ACKS.get(ack_language, SLEEP_ACKS["en"]))
            audio_queue.put("[END_OF_RESPONSE]")
            # SAID BEFORE SHE GOES, and waited for. go_to_sleep tears playback
            # down, so queueing a goodnight and sleeping in the same breath
            # would cut it off half way through -- and standby opens the
            # microphone the moment it is entered, which would then record the
            # rest of it as somebody trying to wake her.
            time.sleep(0.3)                      # let the player pick it up
            quiet_by = time.time() + 8.0
            while ((playback_active.is_set() or not audio_queue.empty())
                   and time.time() < quiet_by):
                time.sleep(0.1)
            ui_invoke("go_to_sleep")
            # Set here as well, rather than left to the UI thread: go_to_sleep
            # runs through root.after and this loop is about to read the flag.
            sleep_event.set()
            time.sleep(0.2)                      # ...and let ui.asleep land
            session_active = False
            silence_counter = 0
            pending_question = pending_language = ""
            retell_buffer, retell_silence_from, retell_nudged = [], 0.0, False
            continue

        # --- "Make a game about volcanoes": Liza writes one (kg_games.make_game) ---
        # Before media playback, which would hear "play a game on..." as a song.
        game_topic = None if is_retell_eval else game_bank.make_game_topic(text)
        if game_topic:
            print(f"[GAMES] Asked out loud for a game about {game_topic!r}", flush=True)
            ui_invoke("make_game", game_topic)
            continue

        # --- MEDIA PLAYBACK: bypasses the LLM entirely, see start_media_playback() ---
        # Skipped for a verdict: `text` is then the student's whole recitation,
        # and a lesson that happens to start with "play..." must not launch mpv.
        media_kind, media_query = (None, None) if is_retell_eval else detect_play_media(text)

        # --- "Shall I open it?" -> yes / no ---
        # Answered before anything else looks at the text, because "yes" on its
        # own means nothing to any other branch and everything to this one.
        if pending_file and not is_retell_eval:
            path, name = pending_file
            reply_language = detect_user_language(text, stt_language)
            brief = len(text.split()) <= 4
            if brief and RE_CONFIRM_YES.match(text):
                pending_file = None
                print(f"[FILE] Confirmed; opening {name}.", flush=True)
                reason, detail = open_file_action(name, path=path)
                reply = (action_failure_sentence(reason, detail, reply_language)
                         if reason not in ("ok", "already")
                         else OPENING_ACKS.get(reply_language,
                                               OPENING_ACKS["en"]).format(name=name))
                audio_queue.put(reply)
                audio_queue.put("[END_OF_RESPONSE]")
                chat_history.append({"role": "user", "content": f"User: {text}"})
                chat_history.append({"role": "assistant", "content": reply})
                chat_history = trim_history(chat_history)
                save_history(chat_history)
                continue
            if brief and RE_CONFIRM_NO.match(text):
                pending_file = None
                reply = FILE_CANCEL_ACKS.get(reply_language, FILE_CANCEL_ACKS["en"])
                audio_queue.put(reply)
                audio_queue.put("[END_OF_RESPONSE]")
                chat_history.append({"role": "user", "content": f"User: {text}"})
                chat_history.append({"role": "assistant", "content": reply})
                chat_history = trim_history(chat_history)
                save_history(chat_history)
                continue
            # Anything else means they moved on. Drop the offer rather than
            # holding it over a later "yes" that was about something entirely
            # different.
            pending_file = None

        # --- "Is there a file about X?" -> say what is there, then ASK ---
        # A question about what exists is not an instruction to open it. Left to
        # the model this became [ACTION: open_file] every time, so asking
        # whether something existed launched it fullscreen -- and on a garbled
        # transcript it opened a file it had invented the name of.
        if not is_retell_eval:
            topic = file_query_topic(text)
            if topic:
                reply_language = detect_user_language(text, stt_language)
                hits = find_files(topic, limit=3)
                print(f"[FILE] Query for {topic!r} -> "
                      f"{[os.path.basename(h) for h in hits]}", flush=True)
                if hits:
                    name = os.path.basename(hits[0])
                    pending_file = (hits[0], name)
                    reply = FILE_FOUND_ACKS.get(reply_language,
                                                FILE_FOUND_ACKS["en"]).format(name=name)
                else:
                    reply = FILE_MISSING_ACKS.get(reply_language,
                                                  FILE_MISSING_ACKS["en"]).format(topic=topic)
                audio_queue.put(reply)
                audio_queue.put("[END_OF_RESPONSE]")
                chat_history.append({"role": "user", "content": f"User: {text}"})
                chat_history.append({"role": "assistant", "content": reply})
                chat_history = trim_history(chat_history)
                save_history(chat_history)
                continue

        # --- THE CAMERA ON AND OFF, answered without the model ---
        # Ahead of the stop/close fast path below on purpose: "कैमरा बंद करो"
        # with music playing is about the camera, and RE_STOP_MEDIA_PHRASE would
        # otherwise take its बंद करो and stop the music instead. "Turn on the
        # camera and tell me what this is" comes back as "look", and is answered
        # by the look block further down.
        camera_cmd = (None if (is_retell_eval or look_requested)
                      else camera.camera_command(text))
        if camera_cmd in ("on", "off"):
            cam_language = detect_user_language(text, stt_language)
            if camera_cmd == "off":
                camera.stop_live("asked to")
                table = CAMERA_OFF_ACKS
            elif camera.start_live():
                table = CAMERA_ON_ACKS
            else:
                table = CAMERA_MISSING if not camera.sensor() else CAMERA_FAILED
            reply = table.get(cam_language, table["en"])
            print(f"[CAMERA] Turned {camera_cmd} by voice: {text!r}", flush=True)
            audio_queue.put(reply)
            audio_queue.put("[END_OF_RESPONSE]")
            chat_history.append({"role": "user", "content": f"User: {text}"})
            chat_history.append({"role": "assistant", "content": f"ANSWER: {reply}"})
            chat_history = trim_history(chat_history)
            save_history(chat_history)
            continue

        # --- THE BOARD, FULL SCREEN: opened, closed, wiped, undone ---
        # Answered without the model, like the camera switch above and for the
        # same reason: plain intent, a local action, and a child waiting with a
        # finger in the air. What these miss, the model catches with
        # [ACTION: board_open] / [ACTION: board_close].
        board_cmd = (None if (is_retell_eval or look_requested or board_asked)
                     else whiteboard.board_command(text, ui))
        if board_cmd:
            board_language = detect_user_language(text, stt_language)
            table = {"open": BOARD_OPEN_ACKS, "close": BOARD_CLOSE_ACKS,
                     "clear": BOARD_CLEARED_ACKS, "undo": BOARD_UNDONE_ACKS}[board_cmd]
            ui_invoke("board_command", board_cmd)
            reply = table.get(board_language, table["en"])
            print(f"[BOARD] {board_cmd} by voice: {text!r}", flush=True)
            audio_queue.put(reply)
            audio_queue.put("[END_OF_RESPONSE]")
            chat_history.append({"role": "user", "content": f"User: {text}"})
            chat_history.append({"role": "assistant", "content": f"ANSWER: {reply}"})
            chat_history = trim_history(chat_history)
            save_history(chat_history)
            continue

        # --- "YES" TO A BUTTON SHE PUT UP ---
        # She offers things as buttons now (offer_visual) rather than asking,
        # but a child will still often just say "yes" or "show me". With one
        # button up, or with the words naming which ("show me the reaction"),
        # that is a tap; anything longer or less certain goes to her, who is
        # told what the buttons are (BUTTONS in the device state).
        offer_index = (None if (is_retell_eval or look_requested or board_asked)
                       else offer_asked_for(text, state.current_offers))
        if offer_index is not None:
            offer = state.current_offers[offer_index]
            print(f"[OFFER] Taken by voice: {text!r} -> {offer['label']}", flush=True)
            ui_invoke("take_offer", offer_index)
            offer_language = detect_user_language(text, stt_language)
            reply = {"hi": "ये लो।", "hinglish": "ये लो।"}.get(offer_language, "Here it is.")
            audio_queue.put(reply)
            audio_queue.put("[END_OF_RESPONSE]")
            chat_history.append({"role": "user", "content": f"User: {text}"})
            chat_history.append({"role": "assistant", "content": f"ANSWER: {reply}"})
            chat_history = trim_history(chat_history)
            save_history(chat_history)
            continue

        # --- FAST PATH: "stop" / "close it", answered without the model ---
        # detect_play_media() above already works this way, and these are the
        # requests that deserve it most: the intent is unambiguous, the action is
        # local, and every second spent deciding is a second the thing they asked
        # to end is still running. Going to the model costs ~0.9s to its first
        # sentence and cannot do better than the regex on a two-word imperative.
        #
        # Guarded on something actually being open or playing, so the same words
        # still reach the model as ordinary conversation when they are not a
        # command -- "stop" in the middle of a lesson is not an instruction if
        # there is nothing to stop.
        if not is_retell_eval and not media_kind:
            playing_now, open_now, _ui_mode = get_device_state()
            fast_action = None
            if playing_now and RE_STOP_MEDIA_PHRASE.match(text):
                fast_action = "stop_media"
            elif open_now and (RE_CLOSE_FILE_PHRASE.match(text)
                               or RE_STOP_MEDIA_PHRASE.match(text)):
                fast_action = "close_file"
            if fast_action:
                print(f"[FAST] {fast_action} without the model: {text!r}", flush=True)
                acks = (MEDIA_STOPPED_ACKS if fast_action == "stop_media"
                        else CLOSED_FILE_ACKS)
                ack_language = detect_user_language(text, stt_language)
                try:
                    complaint = execute_action(fast_action, "", ack_language)
                except Exception as exc:
                    print(f"[ACTION ERROR] {exc}", flush=True)
                    complaint = action_failure_sentence("unknown", "", ack_language)
                reply = complaint or acks.get(ack_language, acks["en"])
                audio_queue.put(reply)
                audio_queue.put("[END_OF_RESPONSE]")
                chat_history.append({"role": "user", "content": f"User: {text}"})
                chat_history.append({"role": "assistant", "content": reply})
                chat_history = trim_history(chat_history)
                save_history(chat_history)
                continue

        # --- FAST PATH: the 3D Explorer (holo/) ---
        # "visualize the heart", and while it is open "zoom in on the left
        # ventricle", "hide the outer layer", "next", "close". A question about
        # it ("what does this part do?") is not taken: it goes to the model,
        # with the explorer described in ON_BOARD.
        if not is_retell_eval and not media_kind:
            reply_language = detect_user_language(text, stt_language)
            reply = holo_bridge.try_command(text, reply_language)
            if reply:
                print(f"[FAST] 3D Explorer: {text!r} -> {reply!r}", flush=True)
                audio_queue.put(reply)
                audio_queue.put("[END_OF_RESPONSE]")
                chat_history.append({"role": "user", "content": f"User: {text}"})
                chat_history.append({"role": "assistant", "content": reply})
                chat_history = trim_history(chat_history)
                save_history(chat_history)
                continue

        # --- FAST PATH: a command for the 3D engine's model on the board ---
        # "rotate it", "cut it in half", "show the left ventricle", "go one
        # level deeper", "change the angle to 60": the engine recognises these
        # itself, in milliseconds, and nothing about them needs the model. Only
        # what it is SURE is a command is taken; a question ("why is this wall
        # thicker?") or anything it does not know comes back untouched and goes
        # on to the model as usual, with the board described in ON_BOARD.
        if not is_retell_eval and not media_kind:
            answer = engine_try(text)
            if answer:
                reply_language = detect_user_language(text, stt_language)
                reply = MODEL3D_DONE_ACKS.get(reply_language) or answer.get("reply") or "Done."
                print(f"[FAST] 3D engine without the model: {text!r} -> {answer.get('reply')!r}", flush=True)
                audio_queue.put(reply)
                audio_queue.put("[END_OF_RESPONSE]")
                chat_history.append({"role": "user", "content": f"User: {text}"})
                chat_history.append({"role": "assistant", "content": reply})
                chat_history = trim_history(chat_history)
                save_history(chat_history)
                continue

        # "Which song?" -> "Shape of You". The answer names a title but has no
        # "play" in it, so on its own it looks like ordinary conversation and
        # used to reach the LLM, which replied "Enjoy!" and played nothing.
        if pending_media_kind and not media_kind:
            candidate = text.strip(" .!?।\"'")
            # Only a short, non-question phrase is plausibly a title; anything
            # else means they changed the subject, so the request is dropped.
            if candidate and len(candidate.split()) <= 8 and not candidate.endswith("?"):
                media_kind, media_query = pending_media_kind, candidate
                print(f"[MEDIA] Title supplied for pending {media_kind} request.", flush=True)
            pending_media_kind = None

        # They asked for media without naming it: ask, and remember we asked.
        if media_kind and not media_query:
            pending_media_kind = media_kind
            reply = "Which song would you like?" if media_kind == "music" else "Which video would you like?"
            print(f"[MEDIA] {media_kind} request with no title; asking.", flush=True)
            audio_queue.put(reply)
            audio_queue.put("[END_OF_RESPONSE]")
            chat_history.append({"role": "user", "content": f"User: {text}"})
            chat_history.append({"role": "assistant", "content": reply})
            chat_history = trim_history(chat_history)
            save_history(chat_history)
            continue

        if media_kind:
            pending_media_kind = None
            ui.set_state("thinking")
            # What they asked for, on the card, before the search has even
            # returned -- the whole request takes upwards of ten seconds and
            # this is the first point at which anything can be shown.
            ui_call(lambda q=media_query: state.ui_instance.set_now_playing(q, loading=True))
            print(f"[MEDIA] {media_kind} request: {media_query}", flush=True)
            hit = search_first_video(media_query, media_kind)
            reply = f"Playing {hit['title']}." if hit else f"I couldn't find a {media_kind} for that."
            if not hit:
                ui_call(lambda: state.ui_instance.set_now_playing(None))

            audio_queue.put(reply)
            audio_queue.put("[END_OF_RESPONSE]")
            # Let the confirmation finish speaking before mpv claims the audio device.
            deadline = time.time() + 15
            while (playback_active.is_set() or not audio_queue.empty()) and time.time() < deadline:
                time.sleep(0.1)

            if hit:
                # Nothing is audible for the first moment anyway, and this keeps
                # the wake-word check off the mic while mpv claims the speaker.
                # Eight seconds rather than two: mpv starting up is the moment
                # the capture side is most likely to stall on this Pi (measured
                # repeatedly -- the barge-in read taken right after a track
                # starts is the one the watchdog keeps having to rescue), and
                # nobody asks Liza to stop a song in the first few seconds of it.
                media_listen_after = time.time() + 8.0
                try:
                    start_media_playback(media_kind, hit)
                except Exception as exc:
                    print(f"[MEDIA ERROR] {exc}", flush=True)
                    # Otherwise the card is left saying "Loading…" for good.
                    ui_call(lambda: state.ui_instance.set_now_playing(None))

            chat_history.append({"role": "user", "content": f"User: {text}"})
            chat_history.append({"role": "assistant", "content": reply})
            chat_history = trim_history(chat_history)
            save_history(chat_history)
            continue

        # --- RE-TELL: collect the recitation instead of answering it ---
        # An examiner does not argue with a candidate halfway through. Each chunk
        # is banked and answered with at most a few words, and the marking happens
        # once, from the whole thing, when they stop -- see the silence branch in
        # the WaitTimeoutError handler above.
        # "What did I miss?" straight after a verdict is a question ABOUT it,
        # not the first words of a new recitation. Banked, it got "Go on." and
        # the student was left without the answer they asked for.
        if (in_retell and not is_retell_eval and not retell_buffer
                and time.time() - retell_verdict_at < RETELL_FOLLOWUP_WINDOW_S
                and RE_RETELL_FOLLOWUP.search(text)):
            is_retell_followup = True
            print("[RE-TELL] A question about the verdict; answering it.", flush=True)

        if in_retell and not is_retell_eval and not is_retell_followup and not board_asked:
            retell_language = detect_user_language(text, stt_language)

            # "That's it, how did I do?" -- an explicit request to be marked, so
            # they do not have to sit out the silence timer. Meaningless with an
            # empty buffer: that is a student who has not started yet.
            mark_now = bool(RE_RETELL_MARK_NOW.search(text)) and bool(retell_buffer)
            # Kept out of the transcript when it is nothing but the request
            # itself; a longer sentence that happens to end in "that's it" still
            # carries content worth marking.
            if not mark_now or len(text.split()) > 6:
                retell_buffer.append(text)
            retell_silence_from = 0.0   # restamped when the mic next opens
            retell_nudged = False

            if mark_now:
                text = " ".join(retell_buffer)
                stt_language = retell_language
                is_retell_eval = True
                print(f"[RE-TELL] Student asked to be marked; "
                      f"evaluating {len(retell_buffer)} chunk(s).", flush=True)
            else:
                print(f"[RE-TELL] Banked chunk {len(retell_buffer)} "
                      f"({len(text.split())} words).", flush=True)
                # No interjection when the recorder cut them off rather than they
                # paused -- they are still mid-sentence and about to continue.
                if not phrase_truncated:
                    acks = RETELL_ACKS.get(retell_language, RETELL_ACKS["en"])
                    audio_queue.put(acks[retell_ack_index % len(acks)])
                    audio_queue.put("[END_OF_RESPONSE]")
                    retell_ack_index += 1
                continue

        # --- LOOK: what the camera sees goes with the question ---
        # "What is this?", "read this page", "check my answer": the camera
        # comes on if it was off, and what it sees right now goes to the model
        # WITH the question, in one call. While it is on, every question goes
        # with what it sees, and the model is the one that can tell "and this
        # one?" from "who was the first prime minister?" (CAMERA_LIVE_NOTE).
        # Decided here, before the model, because the model cannot know that
        # somebody is holding a book up. What the phrases miss she catches
        # herself with [ACTION: look] -- see the ACT block at the foot of the
        # turn, which sends the question round again with look_requested set.
        turn_photo, photo_note, looked = None, CAMERA_LIVE_NOTE, False
        forced = False
        # --- THE BOARD: the page goes with the question ---
        # With the board open full screen and something written on it, every
        # question goes to the model with a picture of the page, by the road a
        # camera photo takes. It outranks the camera: the student is looking
        # at the page, and "check my answer" means the answer on it -- unless
        # they plainly mean the camera, or something in their hands.
        board_sketch, board_thinks, board_works = None, False, False
        # Not while the geometry lab is open over it: they are looking at the
        # figure they are turning, which GEOMETRY in the device state describes.
        if (not (is_retell_eval or is_retell_followup) and camera_cmd != "look"
                and not whiteboard.RE_NOT_THE_BOARD.search(text)
                and not getattr(ui, "geometry_open", lambda: False)()):
            board_sketch = whiteboard.turn_sketch(ui)
        if board_sketch is not None:
            forced, look_requested = look_requested, False
            turn_photo = board_sketch
            photo_note = BOARD_NOTE
            # A question ABOUT the page is worked out before it is answered
            # (board_tuning), and the student is watching her face: a word now
            # says the question landed. "What's the capital of France?" asked
            # with the page up is neither, and is answered at the usual speed.
            board_thinks = board_asked or bool(whiteboard.RE_ABOUT_THE_PAGE.search(text))
            if board_thinks:
                look_lines = BOARD_LOOK_LINES.get(detect_user_language(text, stt_language),
                                                  BOARD_LOOK_LINES["en"])
                audio_queue.put(random.choice(look_lines))
                # Thinking only when the page has something to work out. A
                # reading of this very page still on its way is worth a moment
                # -- she is saying "let me see" over it -- because thinking
                # about a drawing cost one answer nineteen seconds of silence.
                found = whiteboard.found_for(board_sketch.version)
                waited = time.time()
                while (found is None and whiteboard.reading_pending(board_sketch.version)
                       and time.time() - waited < 1.5):
                    time.sleep(0.1)
                    found = whiteboard.found_for(board_sketch.version)
                board_works = whiteboard.needs_working(found, text)
                print(f"[BOARD] {'Working it out' if board_works else 'Nothing to work out'}"
                      f" ({'read' if found is not None else 'not read yet'}"
                      f"{f', waited {time.time() - waited:.1f}s' if time.time() - waited > 0.05 else ''}).",
                      flush=True)
        elif not (is_retell_eval or is_retell_followup):
            forced, look_requested = look_requested, False
            wants = (forced or camera_cmd == "look"
                     or camera.wants_a_look(text, state.current_visual))
            if wants or camera.live():
                look_language = detect_user_language(text, stt_language)
                why = "no_camera"
                if camera.sensor():
                    # Only when it has to come on first, which takes about two
                    # seconds; and not when she asked to look herself, because
                    # she has just said "Show me!".
                    if wants and not forced and not camera.live():
                        audio_queue.put(LOOK_PROMPTS.get(look_language,
                                                         LOOK_PROMPTS["en"]))
                    turn_photo, why = camera.look(text)
                if turn_photo is None and wants:
                    table = {"no_camera": CAMERA_MISSING,
                             "cancelled": CAMERA_OFF_ACKS}.get(why, CAMERA_FAILED)
                    reply = table.get(look_language, table["en"])
                    audio_queue.put(reply)
                    audio_queue.put("[END_OF_RESPONSE]")
                    chat_history.append({"role": "user", "content": f"User: {text}"})
                    chat_history.append({"role": "assistant", "content": f"ANSWER: {reply}"})
                    chat_history = trim_history(chat_history)
                    save_history(chat_history)
                    continue
                if wants:
                    photo_note, looked = CAMERA_LOOK_NOTE, True

        # --- 2. THINK & STREAM ---
        ui.set_state("thinking")
        if is_retell_eval:
            # Cleared before the call, not after: if the request fails, the next
            # silence must not re-submit the same recitation forever.
            retell_buffer, retell_silence_from, retell_nudged = [], 0.0, False
            mode_instruction = RETELL_EVALUATION_PROMPT.format(
                transcript=text, reference=retell_reference(chat_history),
                past=retell_past(active_user_id()))
            retell_verdict_at = time.time()
        elif is_retell_followup:
            mode_instruction = RETELL_FOLLOWUP_PROMPT
        else:
            mode_instruction = MODE_INSTRUCTIONS.get(ui.current_mode, MODE_INSTRUCTIONS["TUTOR"])

        remember_language_request(text)
        user_language = detect_user_language(text, stt_language)
        print(f"[LANGUAGE] heard={stt_language or 'n/a'} -> replying in {user_language}"
              + (" (as asked)" if language_preference() else ""), flush=True)

        # Checked again HERE, not only at the top of the loop. Switch User is a
        # tap on the Tk thread and lands whenever it lands -- typically while
        # ai_loop is already inside a turn, blocked on the microphone. The top
        # of the loop had then already passed, so the answer was built with the
        # PREVIOUS student's conversation still in the window; logs/liza.log
        # shows the swap logging after the reply had been spoken. The band was
        # right, because student_profile_block reads the store live, but the
        # history was not, which is the whole thing per-student history exists
        # to prevent. This is the last point before the prompt is assembled.
        current_user = active_user_id()
        if current_user != history_for:
            save_history(chat_history, history_for)
            chat_history = load_history(current_user)
            history_for = current_user
            forget_language_preference()
            remember_language_request(text)
            user_language = detect_user_language(text, stt_language)
            print(f"[PROFILE] Switched student mid-turn; loaded their history "
                  f"({len(chat_history)} messages).", flush=True)

        # One concept note per answered turn. Here rather than at the eight
        # save_history sites because this is the single point every answered
        # question passes through with `text` still in hand, and because a note
        # is worth taking only for a turn that actually became a lesson.
        #
        # Not on the second pass of a question she asked to look at: the first
        # pass took both notes already.
        if not forced:
            note_learning(text)
        # And anything they said about THEMSELVES, on its own thread; see
        # friend_memory.py. Not from a recitation: RE-TELL is them teaching a
        # chapter back, and "we learned that plants..." is not news about them.
        if ui.current_mode != "RE-TELL" and not forced:
            remember_about_them(text, chat_history)

        # THE GEOMETRY LAB, MEASURED BEFORE SHE ANSWERS. "What's the angle
        # between AG and the bottom face?" names the parts: picked here, on
        # the screen and in GEOMETRY, the measurement is in front of her when
        # she answers -- asked to work it out herself, she explained the method
        # and never said 35.3°.
        if getattr(ui, "geometry_open", lambda: False)() and not is_retell_eval:
            figure = ui.geometry_figure()
            try:
                named = geometry.picks_from_words(figure, text, strict=True)
            except Exception as exc:
                print(f"[GEOMETRY] Could not read the picks in {text!r}: {exc}", flush=True)
                named = []
            if named:
                state.current_geometry = geometry.lab_line(figure, named)
                ui_invoke("geometry_pick", named)
                print("[GEOMETRY] Picked from the question: "
                      + ", ".join(figure.element_name(p) for p in named), flush=True)
        current_time = datetime.now().strftime("%I:%M %p, %A, %B %d, %Y")
        dynamic_system_prompt = UNIVERSAL_SYSTEM_PROMPT.format(
            education_scope=ASSISTANT_SCOPE,
            emotion_persona=EMOTION_PERSONA,
            agentic_actions=AGENTIC_ACTIONS,
            # Above the mode because it changes LESS often than one -- a mode is
            # a tap away, a band only moves on Switch User -- so this ordering
            # keeps the whole fixed prefix cacheable across a mode change. See
            # the section-order note above UNIVERSAL_SYSTEM_PROMPT.
            grade_guidelines=student_profile_block(),
            # What their own textbook says about THIS question, or "". Read on
            # the turn and placed at the very bottom of the prompt: it is the
            # most volatile section there is, so it must not sit in front of
            # anything cacheable -- see the section-order note in prompts.py.
            textbook_context=textbook_block(text),
            domain_guidelines=mode_instruction,
            language_guidelines=LANGUAGE_INSTRUCTIONS[reply_language_for(text, stt_language, user_language)]
            + (LANGUAGE_ASKED_NOTE if language_preference() else ""),
            # Volatile, so it sits at the very bottom with the clock -- see the
            # section-order note above UNIVERSAL_SYSTEM_PROMPT.
            device_state=device_state_block(),
            system_time=current_time
        )

        if chat_history and chat_history[0].get("role") == "system":
            chat_history[0]["content"] = dynamic_system_prompt
        else:
            chat_history.insert(0, {"role": "system", "content": dynamic_system_prompt})

        # The recitation is already quoted in full inside the evaluation prompt;
        # repeating it here would only push the older turns out of the window.
        # The photo itself never goes into the history -- see camera.attach --
        # but the fact that one was shown does, so the turns after it know
        # what her answer was an answer to.
        state.last_turn_at, state.pending_remark = time.time(), None
        if opening:
            # What they are answering. Only now, so that a greeting nobody
            # answered never fills the history.
            chat_history.append({"role": "assistant", "content": f"ANSWER: {opening}"})
            opening = ""
        chat_history.append({"role": "user", "content":
                             "I have finished. Give me your verdict."
                             if is_retell_eval else f"User: {text}"
                             + (" [holding it up to your camera]" if looked else "")
                             + (" [about what is written on your board]"
                                if board_sketch is not None else "")})
        chat_history = trim_history(chat_history)

        pending_action = (None, None)
        # The button for what they asked about, when her reply puts none up
        # itself -- found at the end of the stream, put up after it.
        topic_offer = {"offer": None}
        try:
            result_holder = {}

            def stream_hf(is_search_loop=False):
                try:
                    # Starts the clock on the "let me think" line above; every
                    # path below that queues real speech cancels it.
                    answered = start_thinking_filler(user_language)
                    # A RE-TELL VERDICT IS JUDGED ON THE RECITATION ALONE.
                    #
                    # The recitation is quoted in full inside the system prompt,
                    # and the turn appended below is only "I have finished, give
                    # me your verdict" -- so with the ordinary history attached,
                    # the largest thing in the request is whatever was being
                    # talked about BEFORE, and that is what gets marked. In the
                    # log: the student recited photosynthesis, and was told they
                    # had correctly identified mitochondria but missed the cell
                    # membrane, which was the CO-TELL conversation from earlier.
                    # Twice, word for word, because the recitation was never
                    # being read at all.
                    #
                    # So the evaluation gets the system prompt and the request,
                    # and nothing else. It is a marking job, not a conversation.
                    messages = ([chat_history[0], chat_history[-1]]
                                if is_retell_eval and len(chat_history) >= 2
                                else chat_history)
                    # On the outgoing copy only; also on the second pass after
                    # a web search, whose last user turn is then the results.
                    messages = camera.attach(messages, turn_photo, photo_note)
                    response_stream = (
                        start_chat_stream(messages, max_tokens=BOARD_MAX_TOKENS,
                                          tuning=board_tuning() if board_works else None)
                        if board_sketch is not None else start_chat_stream(messages))
                    
                    buffer = ""
                    full_response = ""
                    emotion_parsed = False
                    is_searching = False
                    # How this reply should be SPOKEN, decided once the emotion
                    # line has been read and then attached to every sentence of
                    # it. None until then, and None means "however you would
                    # have" -- see emotion_delivery.
                    delivery = None
                    # Whether any audio has been queued for THIS reply yet; see
                    # the first-flush note in the splitter below.
                    spoken_anything = False
                    # Questions offering to show something, kept back until the
                    # reply is complete; see RE_ASKS_TO_SHOW.
                    held_back = []

                    def say(text):
                        """Queue spoken text, holding back an offer to show."""
                        out = []
                        for sentence in RE_SENTENCE_SPLIT.split(text):
                            if not sentence.strip():
                                continue
                            if RE_ASKS_TO_SHOW.search(sentence):
                                held_back.append(sentence.strip())
                            else:
                                out.append(sentence.strip())
                        if out:
                            joined = " ".join(out)
                            audio_queue.put((joined, delivery) if delivery else joined)
                        return bool(out)

                    for chunk in response_stream:
                        # Sleep too: see the Sleep note at the top of the loop.
                        if stop_playback_event.is_set() or sleep_event.is_set():
                            break 
                        
                        delta = chunk.choices[0].delta.content
                        if delta is None: continue
                        full_response += delta

                        if "SEARCH:" in full_response:
                            is_searching = True
                            continue
                        
                        if not is_searching and not emotion_parsed:
                            if "ANSWER:" in full_response:
                                emotion_parsed = True
                                # THE LAST "ANSWER:", not the first, and this is
                                # not a nicety -- it is a bug that ate words out
                                # of answers.
                                #
                                # The model intermittently emits the prefix
                                # twice: "ANSWER: EMOTION: curious\nANSWER: A
                                # life cycle is...". split("ANSWER:")[1] is then
                                # the text BETWEEN the two, and everything after
                                # the second one was dropped on the floor. What
                                # the student heard was the answer with its
                                # opening clause missing and the next word
                                # capitalised to cover the seam: "Living thing
                                # goes through during its life..." for "A life
                                # cycle is the series of changes a living thing
                                # goes through during its life...". Three of the
                                # six answers in the last log lost their first
                                # clause this way, and it read as her being
                                # abrupt rather than as anything broken.
                                #
                                # Reading the mood from everything BEFORE the
                                # last one fixes the other half of the same bug:
                                # with the doubled prefix, the text before the
                                # FIRST "ANSWER:" is empty, so the emotion line
                                # was never found and the reply was delivered
                                # flat.
                                head, _, tail = full_response.rpartition("ANSWER:")
                                mood = RE_EMOTION_LINE.search(head)
                                if mood:
                                    ui_invoke("set_emotion", mood.group(1))
                                delivery = emotion_delivery(mood.group(1) if mood
                                                            else None)
                                buffer = tail.lstrip()
                            else:
                                # No "ANSWER:" -- the model drops it now and
                                # then, and every word used to wait for the END
                                # of the reply and go out as one block. See
                                # answer_without_prefix.
                                started = answer_without_prefix(full_response)
                                if started is None:
                                    continue
                                emotion_parsed = True
                                mood_word, buffer = started
                                if mood_word:
                                    ui_invoke("set_emotion", mood_word)
                                delivery = emotion_delivery(mood_word)
                        elif not is_searching:
                            buffer += delta 
                            state.current_ai_response = full_response 

                        # The FIRST flush of a reply is the one the student is
                        # sitting in silence for, and it was being held back
                        # twice over.
                        #
                        # The 25-character gate is the first: her openers are
                        # short by design -- rule 6 asks for "Hmm, tricky." before
                        # the answer -- so the very sentence written to be said
                        # first was under the bar, and waited for the sentence
                        # after it to be generated before either could be spoken.
                        #
                        # Taking sentence_matches[-1] is the second: with two
                        # sentences buffered it ships BOTH, so the first one
                        # waits on the second for no reason. That is the right
                        # trade later in a reply, where fewer, longer TTS
                        # requests keep the speaker fed -- but not for the
                        # opening one, where nothing is playing yet and the only
                        # thing that matters is that something starts.
                        #
                        # So: the first flush goes out at the first sentence
                        # boundary, whatever its length. Everything after it
                        # behaves exactly as before.
                        gate = 0 if not spoken_anything else 25
                        if not is_searching and emotion_parsed and len(buffer) > gate:
                            sentence_matches = list(RE_SENTENCE_SPLIT.finditer(buffer))
                            spans = action_tag_spans(buffer)
                            if spans:
                                sentence_matches = [
                                    m for m in sentence_matches
                                    if not any(a < m.end() <= b for a, b in spans)]
                            if sentence_matches:
                                cut = (sentence_matches[0] if not spoken_anything
                                       else sentence_matches[-1]).end()
                                new_sentences = buffer[:cut].strip()
                                buffer = buffer[cut:]

                                clean = clean_text_for_tts(new_sentences)
                                # Every sentence of the reply carries the same
                                # delivery, so the mood does not change gear half
                                # way through one answer.
                                if clean and say(clean):
                                    spoken_anything = True
                                    answered.set()

                    # THE RAW MODEL OUTPUT, before any cleaning touches it.
                    # Without this a wrong answer cannot be told apart from a
                    # right one that clean_text_for_tts mangled, and that is
                    # exactly the question the log could not answer when she
                    # opened an answer about the shape of the Earth with
                    # "सपाट है." -- "it is flat". Only the reply is logged, not
                    # the prompt: the prompt is the same every turn and the
                    # answer is the part that varies.
                    if full_response.strip():
                        print(f"[LLM RAW] {full_response.strip()[:700]!r}", flush=True)

                    # Reasoning is not an answer, and it must not reach the
                    # history or the action parser either: it talks about tags
                    # ("I could use [ACTION: show_visual...]") it never meant.
                    if not is_searching and RE_THOUGHT_LEAK.match(full_response):
                        if emotion_parsed:
                            full_response = "ANSWER: " + full_response.rpartition("ANSWER:")[2]
                        else:
                            print("[LLM] That reply was the model's reasoning with no answer; "
                                  "not speaking it.", flush=True)
                            full_response = LOST_THREAD_LINES.get(user_language,
                                                                  LOST_THREAD_LINES["en"])
                            emotion_parsed = True
                            buffer = full_response
                            delivery = emotion_delivery("sorry")

                    if not is_searching:
                        if not emotion_parsed:
                            # The reply never carried the contract at all, so
                            # there is no mood to read and the tail is the whole
                            # of it. clean_text_for_tts still strips a stray
                            # EMOTION: line if one turned up without ANSWER:.
                            buffer = full_response
                            delivery = emotion_delivery(None)
                        if buffer.strip() and not sleep_event.is_set():
                            clean = clean_text_for_tts(buffer.strip())
                            # One line per sentence, so a reply cut part-way
                            # is picked up at the sentence that was cut rather
                            # than from the top. See resume_cut_reply.
                            for sentence in RE_SENTENCE_SPLIT.split(clean):
                                if sentence.strip() and say(sentence.strip()):
                                    answered.set()
                        # A reply with no tag at all still gets a button for
                        # the thing the question was about, when this device
                        # can show it (actions.offer_for_topic).
                        tag, tag_param = parse_action(full_response)
                        if tag is None and not (is_retell_eval or is_retell_followup):
                            try:
                                topic_offer["offer"] = offer_for_topic(text, user_language)
                            except Exception as exc:
                                print(f"[OFFER] No topic button ({exc}).", flush=True)
                        # The held-back question: dropped when the reply puts
                        # up the button that answers it, spoken when it does not.
                        if held_back and not sleep_event.is_set():
                            # Or the buttons under their writing on the page are
                            # up already: "Plot it" is there to be tapped.
                            offered = (tag == "offer_visual"
                                       or (tag == "show_visual" and "see" in (tag_param or ""))
                                       or topic_offer["offer"] is not None
                                       or bool(getattr(state.ui_instance, "board_buttons",
                                                       lambda: [])()))
                            if offered:
                                print(f"[OFFER] Not asking out loud, the button is there: "
                                      f"{' '.join(held_back)!r}", flush=True)
                            else:
                                for sentence in held_back:
                                    answered.set()
                                    audio_queue.put((sentence, delivery) if delivery else sentence)

                    if is_searching:
                        try: search_query = full_response.split("SEARCH:")[1].strip()
                        except IndexError: search_query = full_response.replace("SEARCH:", "").strip()
                        
                        search_query = re.sub(r'EMOTION:.*', '', search_query, flags=re.IGNORECASE)
                        search_query = re.sub(r'ANSWER:.*', '', search_query, flags=re.IGNORECASE)
                        search_query = search_query.replace('[', '').replace(']', '').strip()
                        
                        clean_speech_query = clean_text_for_tts(search_query)
                        search_msg = SEARCH_NOTICES[user_language].format(query=clean_speech_query)
                        answered.set()
                        audio_queue.put(search_msg)
                        audio_queue.put("[END_OF_RESPONSE]")

                        ui_call(lambda: state.ui_instance.set_state("thinking", f"Searching for: {search_query}..."))

                        search_context = ""
                        try:
                            with DDGS() as ddgs:
                                try:
                                    answers = list(ddgs.answers(search_query))
                                    if answers and 'text' in answers[0]:
                                        search_context += f"INSTANT ANSWER: {answers[0]['text']}\n\n"
                                except Exception: pass
                                
                                results = list(ddgs.text(search_query, max_results=4))
                                if results: 
                                    search_context += "\n".join([f"- {r['title']}: {r.get('body', r.get('snippet', ''))}" for r in results])
                                
                                if not search_context.strip(): 
                                    raise Exception("Empty results from DDG")
                        except Exception as e:
                            print(f"[SEARCH ERROR] {e}", flush=True)
                            search_context = "The web search failed or no results were found."
                            
                        chat_history.append({"role": "assistant", "content": full_response})
                        chat_history.append({
                            "role": "user", 
                            "content": f"Live web search results:\n{search_context}\n\nAnswer from these ONLY. If they do not contain the answer, say 'I couldn't find the exact data online right now.' Do not guess or change the subject. The results may be in English; you MUST still answer in the student's language and script per rule 2. Start with ANSWER:"
                        })
                        stream_hf(is_search_loop=True)
                        chat_history.pop() 
                        chat_history.pop() 
                        return 

                    # Set on BOTH passes. The search branch above returns as
                    # soon as the second pass finishes, so with this inside the
                    # is_search_loop guard a searched answer reached neither the
                    # history nor the action parser -- the tag on "let me check,
                    # then I'll open your notes" was silently dropped.
                    result_holder['text'] = full_response
                    if not is_search_loop:
                        result_holder['status'] = 'ok'
                        
                except Exception as exc:
                    if not is_search_loop:
                        result_holder['status'] = 'error'
                        result_holder['error'] = str(exc)

            worker = threading.Thread(target=stream_hf, daemon=True)
            worker.start()
            # Longer for the board: it thinks first, and writes out the working.
            worker.join(timeout=45 if board_thinks else 25)

            if worker.is_alive():
                ui.set_state('error')
                audio_queue.put("I'm having trouble thinking right now.")
            else:
                if result_holder.get('status') == 'error': raise RuntimeError(result_holder.get('error'))
                full_response = result_holder.get('text', '').strip()
                pending_action = parse_action(full_response)
                chat_history = remember_reply(chat_history, full_response)
                chat_history = trim_history(chat_history)

        except Exception as e:
            print(f"HF API Error: {e}", flush=True)
            # A 429 is not an outage and must not be described as one: nothing is
            # broken, the minute's token budget is simply spent, and the honest
            # instruction is to ask again shortly. See MAX_HISTORY_BYTES for why
            # this used to fire almost only in Hindi.
            busy = "429" in str(e) or "rate_limit" in str(e).lower()
            table = LLM_BUSY if busy else LLM_UNREACHABLE
            audio_queue.put(table.get(user_language, table["en"]))

        audio_queue.put("[END_OF_RESPONSE]")

        # --- 3. ACT ---
        # After the speaking for most actions, never during it: opening a file
        # steals focus from her own window, and [ACTION: sleep] would otherwise
        # cut her goodbye off mid-word. Same drain-with-a-deadline as the media
        # path above. Never for a RE-TELL verdict: that reply is a mark, not an
        # instruction.
        #
        # But NOT for the actions that end something. Both reasons above are
        # about starting things, and for stopping them the wait is itself the
        # bug: the video the student just asked to close keeps playing for the
        # whole of the sentence explaining that it is closing, which is her
        # entire reply on top of the ~3.3s of pipeline in front of it. Reported
        # as exactly that -- closing a file or a video "could take time".
        # Closing early costs nothing: there is no focus to steal from a window
        # that is going away, and nothing of hers to cut off.
        action_name, action_param = pending_action
        # [ACTION: look] -- she wants to see what they are asking about. The
        # same question goes round the loop again, as if it had just been
        # asked, with the camera open this time; the look block above sees
        # look_requested and answers it with the photo. Her "Show me!" turn is
        # taken back out of the history, so what is left is one question and
        # the answer that actually looked at it.
        if (action_name or "").lower() == "look":
            if (turn_photo is None and not (is_retell_eval or is_retell_followup)
                    and camera.sensor()):
                if chat_history and chat_history[-1].get("role") == "assistant":
                    chat_history.pop()
                if chat_history and chat_history[-1].get("role") == "user":
                    chat_history.pop()
                look_requested = True
                pending_question, pending_language = text, stt_language
                continue
            if board_sketch is not None:
                # The page was in front of her and she still asked to look:
                # she cannot make out what is written on it. The camera is no
                # answer to that -- writing it bigger is.
                audio_queue.put(BOARD_CANT_READ.get(user_language, BOARD_CANT_READ["en"]))
                audio_queue.put("[END_OF_RESPONSE]")
            elif not camera.sensor():
                audio_queue.put(CAMERA_MISSING.get(user_language, CAMERA_MISSING["en"]))
                audio_queue.put("[END_OF_RESPONSE]")
            elif turn_photo is not None:
                # She had the picture and still asked to look: she cannot make
                # out what they mean in it. Going round again would only send
                # the same frame, so the student is told what to do instead.
                audio_queue.put(CAMERA_CANT_SEE.get(user_language, CAMERA_CANT_SEE["en"]))
                audio_queue.put("[END_OF_RESPONSE]")
            # Nothing left to carry out.
            action_name = None
        # Buttons she offered last turn belong to that turn. This reply either
        # offers again, which replaces them, or has moved on.
        if (action_name or "").lower() != "offer_visual":
            clear_offers()
        if topic_offer["offer"] is not None and not action_name:
            offer = topic_offer["offer"]
            print(f"[OFFER] A button for what they asked about: {offer['label']} "
                  f"({offer['kind']} | {offer['payload']})", flush=True)
            set_offers([offer])
        # The 3D Explorer's "Visualize in 3D" button, when the question named
        # something in its catalogue (holo/catalog).
        if not (is_retell_eval or is_retell_followup):
            try:
                holo_bridge.after_reply(text, user_language)
            except Exception as exc:
                print(f"[HOLO] No explorer button ({exc}).", flush=True)
        # A verdict carries exactly one action: its report card. It is written
        # down in the progress log as well as put on the board, which is what
        # lets the next re-tell say whether the weak point has been fixed.
        report = is_retell_eval and is_report_tag(action_name, action_param)
        if report:
            record_retell(action_param, user_language)
        # A verdict may also end in sleep, when "you can go to sleep" is all
        # they said; saying goodnight and then not sleeping would be a lie.
        verdict_sleep = is_retell_eval and (action_name or "").lower() == "sleep"
        if action_name and (report or verdict_sleep
                            or not (is_retell_eval or is_retell_followup)):
            if action_name not in IMMEDIATE_ACTIONS:
                deadline = time.time() + 15
                while (playback_active.is_set() or not audio_queue.empty()) and time.time() < deadline:
                    time.sleep(0.1)
            print(f"[ACTION] {action_name}"
                  f"{':' + action_param if action_param else ''}", flush=True)
            try:
                complaint = execute_action(action_name, action_param, user_language)
                if complaint.startswith(ACTION_DATA_PREFIX):
                    complaint = phrase_action_result(
                        action_param or action_name,
                        complaint[len(ACTION_DATA_PREFIX):], user_language)
            except Exception as exc:
                print(f"[ACTION ERROR] {exc}", flush=True)
                complaint = action_failure_sentence("unknown", "", user_language)
            # Success says nothing: she has already said it. Only a failure is
            # worth speaking, or the student is left believing it worked.
            if complaint:
                audio_queue.put(complaint)
                audio_queue.put("[END_OF_RESPONSE]")
                # AND SHE HAS TO REMEMBER SAYING IT. This sentence is spoken by
                # the device, not generated in the reply, so without this the
                # model never sees it: it listed a folder, the student said
                # "list them", and the answer was "list what exactly?" -- she
                # had no idea she had just been talking about files. Recorded as
                # her own turn, because from the student's side that is what it
                # was: the last thing they heard her say.
                chat_history.append({"role": "assistant",
                                     "content": f"ANSWER: {complaint}"})

        time.sleep(0.5) 
        save_history(chat_history)

# ==========================================
# Main Execution
# ==========================================
def main():
    """Start the assistant. Called by assist.py, which is the file the
    launcher runs."""
    # First, before any request: a slow DNS server was costing whole seconds
    # per turn, and an unstamped log could not show it. See net.py.
    net.stamp_log_lines()
    net.install_dns_cache()
    # ui_instance is the module global that every ui_call() and ui_invoke()
    # reads to find the screen. Without this it would bind a LOCAL here, the
    # global would stay None, and every update sent from the ai thread would
    # be dropped without a word -- see ui_call().
    if "--list-voices" in sys.argv:
        args = sys.argv[sys.argv.index("--list-voices") + 1:]
        list_cartesia_voices(args[0] if args else "")
        sys.exit(0)

    if "--list-mics" in sys.argv:
        list_microphones()
        sys.exit(0)

    if "--calibrate-mic" in sys.argv:
        calibrate_microphone()
        sys.exit(0)

    # "I cannot interrupt her" is not a bug report anyone can act on without
    # numbers, because the answer depends on the room. This produces them.
    if "--calibrate-barge-in" in sys.argv:
        calibrate_barge_in()
        sys.exit(0)

    if not CARTESIA_API_KEY:
        print("[WARNING] CARTESIA_API_KEY is not set. Liza will not be able to speak.", flush=True)
    if not CARTESIA_VOICE_ID and not all(VOICE_IDS.values()):
        print("[WARNING] No Cartesia voice configured. Set CARTESIA_VOICE_ID in .env "
              "(see `python assist.py --list-voices`).", flush=True)

    # A previous run that was killed outright can leave a player still going.
    kill_stray_media()

    player_thread = threading.Thread(target=audio_player_worker, daemon=True)
    player_thread.start()

    if not WEATHER_API_KEY:
        print("[WARNING] WEATHER_API_KEY is not set; the weather panel will stay blank.", flush=True)

    HEADLESS = ("--headless" in sys.argv) or (os.getenv("HEADLESS") == "1")

    if HEADLESS:
        app_ui = HeadlessUI()
        state.ui_instance = app_ui
        # Started only after ui_instance is assigned: weather_worker's first fetch can
        # complete before that point, and ui_call() silently drops updates until then.
        if WEATHER_API_KEY:
            threading.Thread(target=weather_worker, daemon=True).start()
        ai_thread = threading.Thread(target=ai_loop, args=(app_ui, True), daemon=True)
        ai_thread.start()
        try:
            while True: time.sleep(1)
        except KeyboardInterrupt: pass
    else:
        root = tk.Tk()
        app_ui = TutorUI(root)
        state.ui_instance = app_ui
        # THE ROUTING DECISION, made once, before the first turn can happen.
        # No profile at all means a device nobody has set up, so it opens on the
        # picker; a KG profile goes straight to the spelling and story screens
        # and never reaches the normal flow; everyone else lands on the usual
        # screen with their band already in the prompt. Scheduled through
        # root.after so it runs inside the mainloop, where the canvas is real.
        def open_first_screen():
            # Sign-in first (device_login.py). A sign-in has its own children,
            # and Liza reopens as the one used last; another family signs out. A saved phone sign-in is re-checked in the background:
            # only the service REFUSING it asks again -- no internet must never
            # lock a child out.
            if not device_login.current():
                print("[AUTH] Nobody signed in on this device; opening sign-in.", flush=True)
                app_ui.show_signin()
                return
            def recheck():
                netcheck.online(wait=True)   # so the first screen knows
                result = device_login.check()
                print(f"[AUTH] Saved sign-in: {result}.", flush=True)
                if result == "invalid":
                    root.after(0, app_ui.show_signin)
            threading.Thread(target=recheck, daemon=True).start()
            app_ui.open_for_account()
        root.after(600, open_first_screen)
        if WEATHER_API_KEY:
            threading.Thread(target=weather_worker, daemon=True).start()
        ai_thread = threading.Thread(target=ai_loop, args=(app_ui,), daemon=True)
        ai_thread.start()
        threading.Thread(target=watch_live, args=(app_ui,), daemon=True).start()
        # Logged because this process has exited silently more than once with no
        # trace of why: mainloop returning and a torn-down window look identical
        # from outside, and a Tk error would otherwise vanish with the process.
        root.protocol("WM_DELETE_WINDOW",
                      lambda: (print("[EXIT] Window closed by the user.", flush=True),
                               root.destroy()))
        try:
            root.mainloop()
            print("[EXIT] Tk mainloop returned normally (window destroyed).", flush=True)
        except BaseException:
            print("[EXIT] Tk mainloop raised:", flush=True)
            traceback.print_exc()
            raise
        finally:
            _cleanup()

