"""Support articles for a mobile operator, written from templates so every query has known right answers."""
from __future__ import annotations

import random

TOPICS = {
    "roaming": ("roaming charges abroad", ["travel", "international", "abroad", "daily pass", "overseas data"]),
    "esim": ("setting up an eSIM", ["eSIM", "activate", "QR code", "dual SIM", "transfer phone number"]),
    "porting": ("porting your number", ["port", "transfer number", "PIN", "previous carrier", "account number"]),
    "billing": ("understanding your bill", ["invoice", "charges", "autopay", "billing cycle", "late fee"]),
    "voicemail": ("voicemail setup", ["voicemail", "greeting", "password", "visual voicemail", "messages"]),
    "5g": ("5G coverage and devices", ["5G", "coverage map", "compatible phones", "speeds", "network"]),
    "hotspot": ("mobile hotspot and tethering", ["hotspot", "tethering", "laptop", "data allowance", "connected devices"]),
    "lost_phone": ("lost or stolen phone", ["stolen", "lost", "suspend line", "block IMEI", "replacement"]),
}
FILLER = ["You can do this in the app or on the website.", "Changes take effect within a few minutes.",
          "Contact support if the steps below don't work.", "Some plans include this at no extra cost.",
          "Restart your phone after making changes.", "Check that your software is up to date."]


def articles(per_topic: int = 60, seed: int = 0) -> list[dict]:
    rng = random.Random(seed)
    rows, i = [], 0
    for topic, (title, words) in TOPICS.items():
        for k in range(per_topic):
            kw = rng.sample(words, 3)
            body = " ".join([f"This article explains {title}.", f"It covers {kw[0]}, {kw[1]} and {kw[2]}.",
                             *rng.sample(FILLER, 3)])
            rows.append({"id": i, "title": f"{title.capitalize()}: {kw[0]} ({k + 1})", "body": body, "topic": topic})
            i += 1
    return rows


# (query, topic whose articles are the right answers)
QUERIES = [
    ("using my phone while travelling overseas", "roaming"),
    ("international roaming daily pass", "roaming"),
    ("how to activate esim with qr code", "esim"),
    ("transferring my number from another carrier", "porting"),
    ("port pin previous carrier", "porting"),
    ("why are there extra charges on my invoice", "billing"),
    ("set up autopay", "billing"),
    ("change voicemail greeting", "voicemail"),
    ("is my phone 5g compatible", "5g"),
    ("tether my laptop", "hotspot"),
    ("phone was stolen block it", "lost_phone"),
    ("suspend my line", "lost_phone"),
]
