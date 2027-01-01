"""Match a question to one family-approved reply.

The model only sees the questions. A one-based suggestion is not permission
to ignore an explicit change of person, object or requested fact.
"""
from __future__ import annotations

import re


def _plain(text: str) -> str:
    text = re.sub(r"'(s|ve|re|d|ll|m)\b", "", text.casefold().replace("’", "'"))
    return " ".join(re.findall(r"[\w']+", text))


_ALIKE = {word: group.split()[0] for group in (
    "man fella fellow bloke chap gentleman lad", "photo picture photograph portrait painting artwork",
    "woman lady girl", "glasses specs spectacles", "house home", "telly television tv",
    "noise sound", "fireplace mantel mantle mantelpiece hearth",
    "cardigan cardie cardi", "spare spares extra extras replacement", "practice rehearsal",
    "choir chorus", "key keys", "battery batteries", "aid aids", "remote controller", "keysafe lockbox",
    "umbrella umbrellas brolly brollies", "bike bicycle", "sofa couch settee", "phone mobile cellphone", "car automobile",
    "big large huge giant enormous", "small little tiny", "grey gray", "colour color",
    "mum mom mother", "dad father", "gifted gave given", "own owns owner belongs belong whose",
    "buy bought purchase purchased", "named christened", "chose picked selected",
    "beside near", "glove gloves", "shoe shoes", "boot boots", "slipper slippers",
    "robin redbreast", "cover covers", "case cases", "charger chargers", "strap straps",
    "lens lenses", "handle handles", "cable cables", "holder holders", "bag bags",
) for word in group.split()}
_FILLER = set("""a an the is are am was were it that this those these there i me my you he she they them him of in on at to
    for and or but do does did don't know what who where when how which have has had be been going go get got can
    could will would should now then again love dear please oh some any with about up remind tell remember we
    kindly possibly perhaps help need needs duck hey hi say said exactly really just like still anywhere
    above over can't cannot""".split())
_OMIT = {
    "location": "whereabouts place spot put leave left keep kept store stored stash stashed away "
                "find look looking locate seen lost misplaced missing see took out last night use "
                "usually normally somewhere around done gone went moved",
    "name": "name named nickname call called calling give gifted",
    "owner": "own",
    "author": "wrote written authored composer composed by author writer name book novel song called",
    "maker": "whose own work paint painted painter artist made make created create drew done hangs by",
    "status": "cancel cancelled canceled calling called off having hear right happening",
    "time": "time day hour date start starts comes come coming delivered delivery week due arrive arrives",
    "colour": "colour shade",
    "age": "age old",
    "quantity": "many number",
    "size": "size",
    "kind": "kind type",
    "cost": "much cost price worth",
}
_OMIT = {k: set(v.split()) for k, v in _OMIT.items()}
_DAY = set("monday tuesday wednesday thursday friday saturday sunday today tomorrow tonight yesterday".split())


def _role(s: str) -> str:
    def has(pattern):
        return re.search(r"\b(?:" + pattern + r")\b", s)

    if has("why|how come|reason|what made|what happened"):
        return "reason"
    if has("how much|cost|price|worth"):
        return "cost"
    for role, pattern in (
        ("colour", "colou?r|shade"), ("size", "size"), ("kind", "type|kind"),
        ("quantity", "how many|number of"), ("age", "how old|what age"),
    ):
        if has(pattern) and has("what|which|how|tell me"):
            return role
    if has("when|what time|which day|what day|what date|what hour") and not has("who|whose"):
        return "time"
    if has("where|whereabouts|(?:what|which) (?:place|spot|room|drawer|shelf|box|bag|pocket|cupboard)") and not has("who|whose"):
        if has("buy|bought|purchase|purchased|which shop|which store|where .* from"):
            return "source"
        return "location"
    if has("author|authored|writer|wrote|written|composed|composer") and has("who|whose|name|by|author|writer"):
        return "author"
    if has("who|whom|whose|artist|painter|do i know"):
        if has("whose work|who .* by|artist|painter|painted|created|drew"):
            return "maker"
        if has("whose|owns?|owner|belongs?|belonging"):
            return "owner"
        if has("hung|hang|mounted|put up|installed|fixed|framed"):
            return "installer"
        if has("named|christened|came up with|decided|suggested") or (
                has("name|nickname") and has("gave|give|chose|picked")):
            return "originator"
        if has(r"who (?:is |was )?(?:it |that |the )?(?:man|woman|lady|boy|girl|fellow|person|in|on)|depicted|pictured"):
            return "subject"
        if has("paint|made|make|create|who did (?:the|that|this)"):
            return "maker"
        if has("put|left|moved|gave|give|given|gifted|sent|folded|took|called|cancelled|locked|bought|purchased|chose|picked"):
            return "actor"
        return "subject"
    if has("name") and has("face|pictured|depicted") and has("forgot|forgotten|gone|remember"):
        return "subject"
    if has("nickname|name of|name for|what .*name|what .*call(?:ed)?|what .*named"):
        return "name"
    if has("buy|bought|purchase|purchased|which shop|which store"):
        return "source"
    if has("look for|looking for|locate|find|misplaced|missing|seen|done with|lost|lay my hands on"):
        return "location"
    if has("cancel(?:l?ed)?|call(?:ing|ed)? off|is it off|still (?:on|happening)"):
        return "status"
    if has("how to|how (?:can|do|should)|repair|mend|fix|work|broken"):
        return "method"
    if has("what|which"):
        return "thing"
    return ""


def _title(s):
    # Preserve order, repetitions and modifiers. In titles, even ordinary
    # words such as "one" or "red" may distinguish two different works.
    s = re.sub(r"\b(?:do you remember|can you remember|could you tell me|remind me|who was it that|"
               r"who (?:is |was )?(?:the )?|what (?:is |was )?(?:the )?|(?:that |the )?(?:book|novel|song) (?:called )?|"
               r"(?:author|writer|composer)(?: name)?(?: of)?|wrote|written by|authored|composed|again|love|please)\b", " ", s)
    return tuple(re.sub(r"^the ", "", s.strip()).split())


def _describe(text: str) -> tuple:
    plain = _plain(text)
    s = re.sub(r"\b(?:any idea|do you happen to know|would you mind|do you recall|can you recall)\b", " ", plain)
    role = _role(s)
    if role == "author":
        return plain, role, set(_title(s))
    if role == "location":
        s = re.sub(r"\b(?:gone|run|running|went) (?:flat|out|dead)\b", " ", s)
        s = re.sub(r"\b(?:a )?pair of\b|\b(?:lay my hands on|one of those)\b", " ", s)
        s = re.sub(r"\blaces for (?:the |my |our )?(?:shoes|trainers|sneakers)\b", "shoelaces", s)
        s = re.sub(r"\bput (.+?) back(?= (?:please|dear|love|away)\b|$)", r"put \1", s)
        s = re.sub(r"\b(?:a )?(?:fresh|new) set of (batteries|bulbs|fuses)\b", r"spare \1", s)
        s = re.sub(r"\b(?:do|does) (.+?) live$", r"\1", s)
        # A preamble about the speaker's current task isn't part of the object.
        task = re.fullmatch(r"i'm (?:changing|making|doing|finishing|washing|folding|mending|sewing) (?:the |a )?\w+[.!] +(where\b.+)", text.lower().replace("’", "'"))
        if task:
            return _describe(task[1])
        # Join everyday compounds that speech recognition sometimes splits.
        s = re.sub(r"\b(shoe|ear|bed|hand|rain|tooth|sun) (laces?|phones?|room|bag|coat|brush|glasses)\b", r"\1\2", s)
    if role == "name":
        if re.search(r"\btheir \w+ next door\b",s):
            s = re.sub(r"\btheir (\w+) next door\b", r"\1 next door", s)
        s = re.sub(r"\b(?:out back|back yard|behind the house)\b", "backyard", s)
        s = re.sub(r"\b(oak|pine|apple|elm|maple|pear|willow|birch|cherry) tree\b", r"\1", s)
    if role in {"maker", "subject"}:
        s = re.sub(r"\b(?:over|above) the fire\b", "fireplace", s)
    if role == "subject":
        s = re.sub(r"\bin (?:the|a|that|this) frame\b", "photo", s)
        s = re.sub(r"\b(?:the one in|when (?:he|she|they) at home|name|face|clean gone|forgotten)\b", " ", s)
    if role in {"location", "name", "time", "status"}:
        s = re.sub(r"\b(?:our|mine)\b", " ", s)
    objects = {_ALIKE.get(w, w) for w in s.split()} - _FILLER - _OMIT.get(role, set())
    if "spare" in objects:
        objects.discard("new")
    return plain, role, objects


def rank(text: str, answers: list) -> list[int]:
    """Zero-based indices for every entry, strongest overlap first, stable on ties."""
    said, role, words = _describe(text)

    def score(i):
        def similarity(q):
            asked, kind, terms = _describe(q)
            return (said == asked, len(words & terms) / max(1, len(words | terms)), role == kind)
        return max(map(similarity, answers[i]["asked"]))

    return sorted(range(len(answers)), key=score, reverse=True)


# Independent confirmation can explain a circumlocution, but these words
# often select a different member of a set or a different part of an object.
_SPECIFIC = set("""
    his hers her their theirs your yours mum dad brother sister husband wife son daughter
    man woman child baby boy dog cat front back backyard side left right top bottom upper lower
    first second third last new old big small spare red orange yellow green blue purple violet black
    brown grey white silver gold pink navy beige dark light
    charger cord cable plug adapter battery case box holder cover lid handle strap key lock padlock
    lens frame stand bag remote receipt manual shelf drawer pocket door
    bedroom lounge hall kitchen bathroom upstairs downstairs
    one two three four five six seven eight nine ten
""".split()) | _DAY


def _possible_object(plain, role, words, kind, terms):
    """Both model passes need evidence of a referent, independent of verbosity."""
    changed = words ^ terms
    if changed & {"his", "hers", "her", "their", "theirs", "your", "yours", "mum",
                  "dad", "brother", "sister", "husband", "wife", "son", "daughter"}:
        return False
    if kind != "location":
        return True
    if role not in {"", "location"}:
        return False
    # A compound can also be expressed as "covers for the Xs". Match the
    # entire compound, never a cover with the unadorned object it fits.
    if "cover" in words:
        for noun in words - {"cover"}:
            compound = noun.removesuffix("s") + "case"
            if {compound, compound + "s"} & terms:
                words = (words - {"cover", noun}) | ({compound, compound + "s"} & terms)
                break
    if "other" in words and "spare" in terms:
        words = (words - {"other"}) | {"spare"}
    if "shed" in terms and "garden" not in terms and "garden shed" in plain:
        words = words - {"garden"}
    changed = words ^ terms
    if changed & _SPECIFIC or any(w.isdigit() for w in changed):
        return False
    # "Those things I use for ..." describes a purpose in place of a noun.
    # A different named possession is not such a description.
    if not (words & terms) - {"spare", "new", "old", "big", "small"}:
        return bool(re.search(r"\b(?:things?|ones?|what) (?:that )?(?:i|we) (?:use|wear|read|put on)\b", plain))
    # Retain the full target. An unexplained new modifier can be another
    # owner, a part, or a new object sharing only the same surroundings.
    return terms <= words and not (changed - {"usually", "normally", "somehow",
                                               "someplace", "anyplace", "happen", "believe",
                                               "think", "thought", "wonder", "wondering"})


def _match(query, asked, provided, confirmed):
    plain, role, words = query
    original, kind, terms = _describe(asked)
    if role and kind and role != kind:
        return False
    if role == kind == "author":
        return bool(terms) and _title(plain) == _title(original)
    extra, missing = words - terms, terms - words
    if role == kind == "status" and words & _DAY and terms & _DAY:
        if words & _DAY != terms & _DAY and not words & _DAY <= provided:
            return False
        extra -= _DAY
        missing -= _DAY
    if role == kind == "time":
        if ({"day", "date"} & set(original.split()) and "time" in plain.split()
                or {"day", "date"} & set(plain.split()) and "time" in original.split()):
            return False
        for word in extra.copy():
            if len(word) >= 4:
                for suffix in ("man", "woman", "person"):
                    if word + suffix in missing:
                        extra.remove(word)
                        missing.remove(word + suffix)
                        break
    if role == kind == "location":
        container = re.match(r"^(?:which|what) (drawer|shelf|box|bag|pocket|cupboard)\b",plain)
        if container and container[1] in provided:
            extra.discard(container[1])
        extra -= provided & {"bedroom", "lounge", "hall", "kitchen", "bathroom", "upstairs", "downstairs"}
    if role == kind == "subject" and "photo" in terms and terms & {"man", "woman", "child"}:
        # A longer description of someone pictured may include where it hangs.
        # Keep other people, owners, names and distinguishing details intact.
        extra -= {"wall", "by", "wardrobe", "looking", "ever", "so", "himself", "herself",
                  "young", "smiling", "happy", "pleased", "standing", "sitting", "hanging"}
    if role == kind and role and terms and not extra and not missing:
        return True
    if not confirmed:
        return False
    if not _possible_object(plain, role, words, kind, terms):
        return False
    changed = extra | missing
    if changed & _SPECIFIC or any(w.isdigit() for w in changed):
        return False
    # Do not infer a title, named person or owner from an ungrounded allusion.
    if role in {"author", "owner", "actor", "originator"} or kind in {"author", "owner", "actor", "originator"}:
        return False
    if role == kind == "time" and not terms & words:
        return False
    if role == kind and terms and words:
        # Shared qualifiers alone (e.g. "spare") cannot license substitution.
        # A noun phrase attached to a known object may name a part.
        if (terms & words and not (terms & words) - _SPECIFIC
                or max(len(extra), len(missing)) <= 2
                or terms <= words and re.search(r"\b(for|from|of|attached to|hanging|inside|beside)\b", plain)):
            return False
    return True


def _person_query(plain, role, names):
    """A person's name can also modify the actual target, e.g. their coat."""
    if role not in {"", "location", "time"}:
        return False
    if re.search(r"\bseen (?:him|her)\b", plain) and re.search(r"\bwaiting\b", plain):
        return True
    person = r"(?:my )?(?:" + "|".join(re.escape(w) for w in names) + r")"
    if re.search(rf"\b{person} (?:(?:he|she) )?(?:side of the bed|(?:should |has |is )?(?:been |come |coming )?home\b|"
                 r"(?:coming|late|back|here|there|yet)\b)", plain):
        return True
    return bool(re.search(
        rf"\b(?:where(?: is| was| did| has)?|seen|waiting for|looking for|find) "
        rf"(?:{person}|he|she|him|her)(?:$| (?:got|gone|went|go|himself|herself|yet|again|today|now|tonight|please|love|dear)\b)",
        plain))


def reviewable(item, text):
    """Reject unambiguous conflicts even if both semantic passes like the match."""
    if item.get("words") or len(text) > 400:
        return False
    q, role, words = _describe(text)
    old, category, terms = _describe(item["asked"][0])
    if not _possible_object(q, role, words, category, terms):
        return False
    if role == category == "author" and _title(q) != _title(old):
        return False
    if role in {"cost", "age", "size", "colour", "quantity", "reason", "originator", "installer"} and role != category:
        return False
    if category == "maker" and re.search(r"\b(?:gave|gifted|bought|owns|purchased|hung|donated)\b", q):
        return False
    if category == "location" and role in {"actor", "owner", "source", "maker", "method"}:
        return False
    if category == "time" and role == "time" and (
            bool(re.search(r"\b(?:what|which) (?:day|date)\b", old)) and "what time" in q):
        return False
    if (terms & _DAY and words & _DAY and terms & _DAY != words & _DAY):
        return False
    for group in ("red orange yellow green blue purple black grey white silver gold pink navy beige brown",
                  "husband wife brother sister mum dad daughter son",
                  "left right", "top bottom", "front back"):
        choices = set(group.split())
        if terms & choices and words & choices and (terms & choices) != (words & choices):
            return False
    return True


def choose(items, said: str, same: int, *, trusted: bool = False) -> dict | None:
    """trusted requires a separate check of BOTH the referent and the fact.

    A bare shortlist index cannot override a mismatch or disambiguate ties.
    """
    query = _describe(said)
    plain, role, words = query
    if not plain:
        return None
    exact, strong, suggestions, fragments = [], [], [], []
    for n, item in enumerate(items, 1):
        if any(_plain(q) == plain for q in item["asked"]):
            exact.append(item)
            continue
        provided = set(_plain(" ".join(item.get("say", ()))).split())
        if any(_match(query, q, provided, False) for q in item["asked"]):
            strong.append(item)
            continue
        # A deictic fragment needs a listener and a unique subject to point at.
        if same and not role and re.fullmatch(r"(?:that|this) \w+", plain):
            _, kind, terms = _describe(item["asked"][0])
            if kind == "subject" and words and words <= terms and words & {"man", "woman", "child"}:
                fragments.append((n, item))
                continue
        names = item.get("words", ())
        if names:
            if any(re.search(rf"\b{re.escape(w)}\b", plain) for w in names) and _person_query(plain, role, names):
                suggestions.append(item)
        elif trusted and n == same and _match(query, item["asked"][0], provided, True):
            suggestions.append(item)
    if len(fragments) == 1 and fragments[0][0] == same:
        suggestions.append(fragments[0][1])
    best = exact or strong or suggestions
    return best[0] if len(best) == 1 else None
