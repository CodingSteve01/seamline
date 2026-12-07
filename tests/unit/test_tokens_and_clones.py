from seamline.domain.detectors.clones import detect, similar_pairs
from seamline.domain.tokens import fingerprints, tokens

EDITOR = """
<template><input :value="model" @input="onInput" class="editor" /></template>
<script setup lang="ts">
const props = defineProps<{ value: string; readonly: boolean; required: boolean }>()
const emit = defineEmits<{ change: [value: string] }>()
function onInput(event: Event) {
  const target = event.target as HTMLInputElement
  if (props.readonly) { return }
  if (props.required && target.value.length === 0) { emit('change', props.value); return }
  emit('change', target.value.trim())
}
function format(value: string): string { return value.length > 80 ? value.slice(0, 77) + '...' : value }
function validate(value: string): boolean { return !props.required || value.length > 0 }
</script>
"""
OTHER = "\n".join(
    f"export function step{i}(input: number): number {{ return input * {i} + offset{i} }}" for i in range(40)
)


def test_literals_are_normalised_and_comments_dropped() -> None:
    assert tokens("x = 'a' + 42 // note\n/* block */ y") == ["x", "=", "$S", "+", "$N", "y"]


def test_renamed_copy_keeps_most_fingerprints() -> None:
    copy = EDITOR.replace("onInput", "handleInput").replace("'...'", "'…'")
    a, b = fingerprints(EDITOR), fingerprints(copy)
    assert len(a & b) / len(a | b) > 0.5


def test_copies_are_one_finding_and_unrelated_code_none() -> None:
    prints = {
        "mail/MailEditor.vue": fingerprints(EDITOR),
        "phone/PhoneEditor.vue": fingerprints(EDITOR.replace("trim()", "replace(/ /g, '')")),
        "text/TextEditor.vue": fingerprints(EDITOR + "\nconst extra = 1\n"),
        "math/steps.ts": fingerprints(OTHER),
    }
    findings = detect(prints, 0.5)
    assert [f.files for f in findings] == [("mail/MailEditor.vue", "phone/PhoneEditor.vue", "text/TextEditor.vue")]
    assert findings[0].factor > 0.8


def test_small_files_are_never_clones() -> None:
    tiny = fingerprints("export const a = 1")
    assert similar_pairs({"a.ts": tiny, "b.ts": tiny}, 0.5) == []


def test_a_url_inside_a_string_is_a_string_not_a_comment() -> None:
    assert tokens('const u = "http://x.y/z"; f(1) // done') == ["const", "u", "=", "$S", ";", "f", "(", "$N", ")"]
    assert tokens("a /* b */ c\n  # note\nd") == ["a", "c", "d"]
