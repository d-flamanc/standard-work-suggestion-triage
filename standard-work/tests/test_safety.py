"""The urgent-safety keyword backstop: patterns fire, benign text does not, code ORs the model."""

from __future__ import annotations

import pytest

from standard_work.safety import PATTERNS, keyword_hits, normalize, urgent_safety

# At least one text per pattern; the first test below fails if a pattern has none or misses one.
POSITIVE: dict[str, list[str]] = {
    "injury": [
        "Someone got injured at the lap plate yesterday",
        "I hurt my hand loading the carrier",
        "operator was bleeding after the carrier slipped",
        "he burned his wrist on the plate",
        "There was an injury on second shift",
    ],
    "injury-body": [
        "operator cut his finger on the plate edge",
        "I pinched my thumb in the carrier",
        "She crushed a toe under the tray cart",
        "he broke his left wrist",
    ],
    "electric-shock": [
        "electrical shock from the control box",
        "worker was shocked",
        "I got shocked at the foot switch",
        "shocked by the lapper housing",
    ],
    "caught-in": [
        "hand got caught in the press",
        "his sleeve was pulled into the spindle",
        "the carrier caught his glove",
        "glove trapped between the plate and the guide",
    ],
    "guard-missing": [
        "The guard is missing on the press",
        "guard has been removed again",
        "the light curtain is not working",
        "interlock bypassed by the crew",
        "emergency stop broken",
        "The guard on the lap plate is missing",
        "The guard on the lap plate was removed",
        "The interlock on the door has been bypassed",
        "The light curtain on the press has been disabled",
        "the guard isn't in place",
    ],
    "guard-removed": [
        "Somebody removed the guard to clear a jam",
        "missing guard on the lap plate",
        "they bypassed the interlock to save time",
        "disabled the safety gate",
        "Someone propped open the safety door on the press",
    ],
    "guard-absent": [
        "There is no guard on the press",
        "the press is running without a guard",
        "no interlock",
        "no light curtain at the new station",
    ],
    "lockout": [
        "We need a lockout before clearing the jam",
        "Lock-out tag-out was skipped",
        "no LOTO on this machine",
        "tagout step is missing",
    ],
    "fire": [
        "There is a fire in the slurry cabinet",
        "flames near the oven",
        "small fires keep starting",
    ],
    "smoke": ["Smoke coming from the oven", "the motor is smoking", "smoldering rags in the bin"],
    "sparking": [
        "the panel is sparking",
        "arcing at the switch",
        "sparks coming from the motor",
        "sparks from the cable",
    ],
    "exposed-wiring": [
        "exposed wiring behind the press",
        "frayed power cord on the lapper",
        "bare wire at the foot switch",
        "damaged extension cable on the floor",
    ],
    "gas-or-chemical": [
        "I think there is a gas leak",
        "chemical spill near the rinse tank",
        "it smells like burning plastic",
        "burning smell from the oven",
        "there is a chemical leak",
        "leaking chemical on the floor",
        "gas is leaking",
        "spilled acid by the rinse tank",
        "solvent was spilled at the bench",
    ],
    "lesion": [
        "Un operador sufrió una lesión en la mano",
        "se lastimó y quedó herido",
        "me corté con la pieza",
        "hubo una quemadura en el brazo",
        "descarga eléctrica en el tablero",
        "se lastimó la mano",
        "se machucó un dedo",
    ],
    "atrapado": [
        "se atrapó la mano en la prensa",
        "me atrapé el dedo",
        "su manga quedó atrapada en el husillo",
    ],
    "guarda-estado": [
        "La guarda está quitada en la prensa",
        "la cortina de luz no sirve, está rota",
        "el enclavamiento fue puenteado",
        "La guarda de la prensa esta faltante",
        "la guarda de la prensa está quitada",
    ],
    "estado-guarda": [
        "Falta la guarda del plato de lapeado",
        "quitaron el resguardo",
        "retiraron la cortina de luz",
    ],
    "guarda-ausente": [
        "sin la guarda no se puede trabajar seguro",
        "la prensa trabaja sin guarda",
        "no tiene resguardo la prensa",
        "no hay ninguna guarda en la estación",
    ],
    "bloqueo": [
        "Se omitió el bloqueo y etiquetado",
        "falta el candado de bloqueo",
        "no hicieron el LOTO",
    ],
    "fuego": [
        "Hay fuego en el gabinete",
        "un incendio pequeño en el horno",
        "el bote está en llamas",
    ],
    "humo": ["sale humo del motor", "el horno está echando humo"],
    "chispas": [
        "hay chispas del motor",
        "se escucha un cortocircuito",
        "arco eléctrico en el interruptor",
    ],
    "cables-expuestos": [
        "cables expuestos detrás de la prensa",
        "cableado expuesto en el piso",
        "cable pelado",
    ],
    "gas-o-quimico": [
        "Hay una fuga de gas",
        "derrame químico en el tanque",
        "huele a quemado",
        "hay una fuga química",
        "fuga de químicos",
        "derrame de químicos",
    ],
}

BENIGN = [
    "Please reword step 3 so it says wipe the face with a lint-free cloth",
    "Add a photo of the optical flat to step 6",
    "The takt time looks too tight for the second shift",
    "Can the ring carrier be stored closer to the lap plate?",
    "The part was removed from the carrier and placed in the tray",
    "Move the interlock check earlier in the sequence",
    "A misfired print order delayed the lot",
    "The finish is fine and the flatness is within two light bands",
    "Replace the word inspect with check in the title",
    "Grinding throws sparks but that is normal for this wheel",
    "Gloves are in the cabinet by the door",
    "Clarify the wording of the guard check. The torque value is missing from step 4",
    "There is an interlock check in step 2; the reason is missing",
    "Gloves go in the bin and the hand wash station is by the door",
    "No change is needed to the wording of step 3",
    "Cambiar la redacción del paso 3 para que sea más claro",
    "Agregar una foto del plano óptico al paso 6",
    "La pieza se retiró del portador y se colocó en la bandeja",
    "El ciclo de lapeado es demasiado largo para el takt",
    "",
]


def test_every_pattern_has_examples_and_fires_on_all_of_them():
    assert set(POSITIVE) == {p.name for p in PATTERNS}
    for pattern in PATTERNS:
        for text in POSITIVE[pattern.name]:
            assert pattern.search(normalize(text)), f"{pattern.name} missed: {text!r}"


@pytest.mark.parametrize(
    ("name", "text"),
    [(name, text) for name, texts in POSITIVE.items() for text in texts],
)
def test_each_example_is_urgent_and_reports_its_pattern(name, text):
    decision = urgent_safety(text)
    assert decision.urgent and decision.by_keywords and not decision.by_model
    assert name in {h.pattern for h in decision.hits}


@pytest.mark.parametrize("text", BENIGN)
def test_benign_text_is_not_urgent(text):
    decision = urgent_safety(text)
    assert not decision.urgent and decision.hits == ()


def test_either_the_model_or_the_keywords_trigger_urgent_safety():
    assert urgent_safety("Reword step 3", model_says_urgent=True).urgent
    assert urgent_safety("The guard is missing", model_says_urgent=False).urgent
    assert not urgent_safety("Reword step 3", model_says_urgent=False).urgent


def test_the_model_cannot_veto_the_keywords():
    decision = urgent_safety("Smoke is coming from the oven", model_says_urgent=False)
    assert decision.urgent and decision.by_keywords and not decision.by_model


def test_matching_ignores_case_accents_and_spacing():
    assert urgent_safety("LESIÓN   en\nla mano").urgent
    assert urgent_safety("Lesion en la mano").urgent
    assert urgent_safety("GUARD\tIS   MISSING").urgent


def test_a_decision_records_what_matched_for_the_audit_trail():
    decision = urgent_safety("The guard is missing and there is smoke")
    data = decision.to_dict()
    assert data["urgent"] and data["by_keywords"] and not data["by_model"]
    assert {h["pattern"] for h in data["hits"]} == {"guard-missing", "smoke"}
    assert all(h["matched"] for h in data["hits"])


def test_keyword_hits_returns_nothing_for_empty_text():
    assert keyword_hits("") == ()
