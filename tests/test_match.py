"""Check both retrieval and the final decision, including bad model suggestions."""
import unittest

from sayitback import book, match, night


class WrittenAnswers(unittest.TestCase):
    def check_pair(self, asked, answer, yes, no):
        plan = {"answers": []}
        book.teach(plan, asked, [answer], "Ruth")
        for text in (*yes, *no):
            for same, alone in ((0, True), (0, False), (1, False)):
                with self.subTest(text=text, same=same, alone=alone):
                    got = night.written(plan, text, same=same, alone=alone)
                    self.assertIs(got, plan["answers"][0] if text in yes else None)

    def test_requested_container_needs_evidence(self):
        self.check_pair("Where are the spare towels?", "The spare towels are on the top shelf.",
                        ["Which shelf are the spare towels on?", "I'm washing the sheets. Where are the spare towels?"],
                        ["Which drawer are the spare towels in?", "Where is the spare towel shelf?"])

    def test_creating_is_different_from_hanging_or_being_shown(self):
        self.check_pair("Who painted the picture over the fireplace?", "Jo made the painting.",
                        ["That painting above the mantel, whose work is it?"],
                        ["Who hung the picture over the fireplace?", "Who’s the woman in that picture?"])

    def test_location_is_specific_to_the_thing_and_owner(self):
        self.check_pair("Where did I leave my hearing aids?", "Your hearing aids are by your bed.",
                        ["I took my hearing aids out last night. Where did I put them?",
                         "Where should I look for my hearing aids? I can't see them anywhere."],
                        ["Where's the charger for my hearing aids?", "Where are his hearing aids?",
                         "Where did I buy my hearing aids?", "Who put the hearing aids away?",
                         "Where did I leave my glasses?"])

    def test_similar_names_are_not_interchangeable(self):
        self.check_pair("Where do I keep my spare key for the garden gate?", "Your key is in the kitchen.",
                        ["Where did I stash the extra key for the garden gate?"],
                        ["Where do I keep my spare padlock for the garden gate?",
                         "Where do I keep my spare key for the side gate?", "What size is my spare key for the garden gate?"])

    def test_a_reason_or_a_person_is_not_a_status(self):
        self.check_pair("Is tomorrow's tennis practice cancelled?", "Thursday tennis practice is cancelled.",
                        ["Are we still having tennis practice tomorrow or is it off?",
                         "Did I hear right about them calling off Thursday's tennis practice?"],
                        ["How come they cancelled tennis practice?", "Who cancelled tennis practice?",
                         "Is Friday's tennis practice cancelled?"])

    def test_ambiguous_short_forms_are_withheld(self):
        plan = {"answers": []}
        book.teach(plan, "Where are my spectacles?", ["The green case."], "Ruth")
        book.teach(plan, "Where are my glasses?", ["The red box."], "Tom")
        self.assertIsNone(night.written(plan, "Where are my specs?", 2, False))
        self.assertEqual(night.written(plan, "Where are my glasses?", 1, False)["by"], "Tom")

    def test_shortlist_includes_a_late_match_by_alias_without_sharing_the_reply(self):
        answers = [{"asked": [f"Where's key {i}?"]} for i in range(40)]
        answers[-1]["asked"].append("Where's my coat?")
        order = match.rank("Where’s my coat", answers)
        self.assertEqual(order[0], 39)
        self.assertEqual(sorted(order), list(range(len(answers))))

    def test_owner_and_object_are_both_specific(self):
        self.check_pair("Who owns the little red car?", "The car is Kate's.",
                        ["Whose is the small red car?", "Who does the small red car belong to?"],
                        ["Who bought the little red car?", "Who owns the little blue car?",
                         "Who drives the little red car?", "Who owns the big red car?"])
        self.check_pair("Where is my bicycle?", "The bike is in the shed.",
                        ["My bike, any idea where I left it?", "Have you seen my bike anywhere?"],
                        ["Where is your bike?", "Where are my bike keys?", "Where did I buy my bike?"])

    def test_attributes_titles_and_different_people(self):
        self.check_pair("What colour is my hat?", "The hat is black.",
                        ["What color is my hat?"], ["How old is my hat?", "What size is my hat?"])
        self.check_pair("Who wrote The Red Planet?", "Lin wrote The Red Planet.",
                        ["Who is the author of The Red Planet?"],
                        ["Who wrote The Planet?", "Who wrote The Red Planet Two?",
                         "Who wrote The Planet Red?", "When was The Red Planet written?"])
        self.check_pair("What is my dog's name?", "The dog is called Pip.",
                        ["What do we call my dog?"], ["What is my cat's name?",
                         "What is my dog's owner's name?", "Who named my dog?"])

    def test_confirmed_circumlocution_requires_matching_reference_and_fact(self):
        entries = [{"asked": ["Where are my glasses?"]}, {"asked": ["Where is my coat?"]}]
        said = "I can't find those things I use for reading the paper."
        self.assertIsNone(match.choose(entries, said, 1))
        self.assertIsNone(match.choose(entries, said, 0, trusted=True))
        self.assertIs(match.choose(entries, said, 1, trusted=True), entries[0])
        for text in ("Where is my glasses case?", "Who moved my glasses?", "Where are her glasses?",
                     "Where is my watch?", "How much were my glasses?"):
            self.assertIsNone(match.choose(entries, text, 1, trusted=True), text)

    def test_named_person_and_their_belongings(self):
        from sayitback.family import new_plan
        entries = new_plan()["answers"]
        for trusted in (False, True):
            for text in ("Where are Arthur's keys?", "Where is my husband's wallet?",
                         "Where can I find the coat for Arthur?", "Have you seen Arthur's slippers?"):
                self.assertIsNone(match.choose(entries, text, 1, trusted=trusted), text)
            for text in ("Where is my husband?", "Is Arthur home yet?", "Where has Arthur gone?"):
                self.assertIs(match.choose(entries, text, 1, trusted=trusted), entries[0])

    def test_second_pass_cannot_override_a_different_object(self):
        import datetime
        from sayitback import rehearsal
        today = datetime.date(2027, 1, 6)
        entry = {"asked": ["Where are my glasses?"]}
        for text in ("Where's my glasses case?", "Where are his glasses?", "Where is my watch?",
                     "I'm looking for my favourite umbrella from the fair.",
                     "Where are Jo's glasses?", "Where is the cleaning cloth for my glasses?",
                     "Please find the new lenses for my glasses."):
            with self.subTest(text=text):
                self.assertFalse(match.reviewable(entry, text))
                for verified in (False, True):
                    self.assertIsNone(rehearsal.select([entry], text, today, 1,
                                                       trusted=True, verified=verified))

    def test_reviewer_accepts_equivalent_compounds_and_names(self):
        import datetime
        from sayitback import rehearsal
        for asked, said in (
                ("Where are my spare pillowcases?", "Where are the extra covers for the pillows?"),
                ("Where are my spare shed keys?", "Where are the other keys for the garden shed?"),
                ("What do we call the robin?", "What do we call the redbreast?")):
            entry = {"asked": [asked]}
            with self.subTest(text=said):
                self.assertTrue(match.reviewable(entry, said))
                self.assertIs(rehearsal.select([entry], said, datetime.date(2027, 1, 6), 1,
                                               trusted=True, verified=True), entry)
