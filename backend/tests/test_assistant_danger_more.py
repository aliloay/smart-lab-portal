"""Dangers that were missed on 30 Dec 2026, and harmless sentences with the same words."""
import pytest

from app.services.assistant import engine


@pytest.mark.parametrize("said", [
    "flames coming out of the printer", "smoke coming from the server", "sparks flying out of the socket", "gas leaking out of the bottle",
    "flames shooting up behind the bench", "the lipo is hissing and swelling", "the lipos are swollen",
    "we need an ambulance in the robotics lab", "he needs an ambulance at the lab", "we need first aid in room 224",
    "water is leaking onto the power strip", "water dripping onto the extension cord"])
def test_a_danger_gets_the_emergency_text(said):
    assert engine.danger(said) is not None


@pytest.mark.parametrize("said", [
    "smoke coming from the simulation video looks fake", "flames coming from the sensor report are wrong", "data coming out of the sensor",
    "which lipo does the robot use", "is the lipo charged", "how do i store a lipo battery",
    "do we need a doctor for the study", "we need a doctor appointment slot", "does the lab need first aid training", "the water bottle is on the table"])
def test_the_same_words_without_a_danger_do_not(said):
    assert engine.danger(said) is None
