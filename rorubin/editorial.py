"""English review cues. A match invites a question; it never identifies an author."""

import re

# Each semantic test is also the editor's question beside the local evidence.
TESTS = {
    "waffle": (
        r"\b(?:in (?:the )?(?:broader|wider|larger) (?:context|scheme) of (?:things|this discussion)|there (?:is|are) (?:a lot|much|many (?:different )?(?:things|factors|aspects)) to (?:unpack|consider|take into account)|before (?:we|i) (?:dive|delve|get) into (?:that|this|the details)|at the end of the day|it goes without saying)\b",
        "Does the passage spend the reader’s time announcing, circling or recapping a point it could make directly?",
    ),
    "claudism": (
        r"\b(?:i(?:['’]d| would) (?:gently |slightly )?push back (?:a (?:bit|little) )?(?:on|here)|i want to (?:be (?:very |really )?(?:honest|clear|careful|direct) (?:with you|here|about)|(?:gently )?(?:name|flag) (?:something|one thing))|(?:what|the part that) (?:really )?stands out to me (?:here )?is|there['’]s something (?:quite |really )?(?:interesting|important|powerful|striking) (?:here|about)|(?:that|this) feels (?:really )?important to (?:name|sit with))\b",
        "Does the writer perform candour, sensitivity or fascination instead of stating the observation? Allow a real disclosure.",
    ),
    "pablum": (
        r"\b(?:every (?:challenge|obstacle) is an opportunity|the (?:journey|process) (?:itself )?is (?:just )?as important as the (?:destination|outcome)|(?:embrace|navigate) (?:the )?(?:complexity|uncertainty|journey|change)|(?:foster|drive|create|make|spark) (?:a )?(?:meaningful|positive|lasting) (?:change|impact|difference)|(?:a )?(?:powerful|timely|important|poignant) reminder that|the power of (?:human )?(?:connection|resilience|collaboration))\b",
        "Does a comforting truism take the place of a specific claim, consequence or example?",
    ),
    "pooh-poohing": (
        r"\b(?:(?:while |although )?(?:your|these|those|such) (?:concerns?|fears?|worries|objections?) (?:is|are|may be) (?:certainly |entirely )?(?:valid|understandable|legitimate|well[- ]intentioned),? (?:but |yet |it['’]s |it is |we (?:should|must) )|(?:you(?:['’]re| are) (?:just |probably )?(?:overthinking|overreacting)|let['’]s not (?:get carried away|blow this out of proportion)|(?:merely|just) (?:an? )?(?:anecdote|edge case|perception issue)|nothing to (?:worry about|see here)))\b",
        "Does the reply minimise an objection, patronise its author or reassure without addressing the strongest evidence? Allow a reasoned rebuttal.",
    ),
    "hedge-stack": (
        r"\b(?:(?:may|might|could|can) (?:arguably|potentially|possibly|perhaps|conceivably|in some sense)|(?:perhaps|arguably|potentially|possibly) (?:it |this |that |one |we )?(?:might|could|may)|(?:it (?:could|might|may) (?:well )?be argued|one could (?:perhaps )?argue) that|(?:somewhat|rather|fairly) (?:unclear|uncertain|debatable) (?:as to )?whether|i(?:['’]m| am) not (?:entirely |quite )?sure (?:that )?i would necessarily)\b",
        "Do stacked hedges obscure the claim without identifying a source, probability or condition of uncertainty? Preserve honest uncertainty.",
    ),
    "false-balance": (
        r"\b(?:the truth (?:probably |often |usually )?lies somewhere in (?:the )?(?:middle|between)|(?:there are )?(?:valid|good|compelling) (?:points|arguments) on both sides|both sides (?:have|make) (?:valid|good|legitimate) (?:points|arguments)|it['’]s (?:a )?(?:complex|nuanced) (?:issue|question) with no (?:easy|simple) answers?)\b",
        "Does the text give positions equal weight without weighing their evidence or answering the question?",
    ),
    "sycophancy": (
        r"(?:^|(?<=[.!?\n]))[ \t]*(?:(?:that(?: is|['’]s) (?:a |an )?)?(?:really |very |particularly )?(?:great|excellent|fantastic|insightful|thoughtful|profound) (?:question|point|observation)|you(?:['’]re| are) (?:absolutely|completely|entirely) right(?: to (?:ask|flag|raise) (?:this|that))?|i (?:absolutely )?love (?:this question|the way you['’]ve framed this))(?=[.!,:;\s]|$)",
        "Does the answer praise or agree with the questioner before checking the premise? Allow specific earned credit.",
    ),
    "manufactured-profundity": (
        r"\b(?:let that sink in|(?:and )?that(?:['’]s| is) (?:where the magic happens|what makes (?:it|this) (?:so )?(?:powerful|profound))|read that again|(?:and )?that changes everything|(?:here['’]s|and here['’]s) (?:the twist|the kicker|where it gets interesting)|(?:quietly|fundamentally) (?:reshapes?|redefines?|changes?) (?:everything|what it means to))\b",
        "Does the writer instruct the reader to be impressed without earning the emphasis? Allow purposeful dramatic timing.",
    ),
    "canned-pivot": (
        r"\b(?:it isn['’]t|it(?: is|['’]s) not|this is(?:n['’]t| not)) [^.!?\n]{1,85}?(?:[.;,:]| [—–-])[ \t]*(?:it['’]s|it is|this is)\b",
        "Does a staged reversal manufacture a contrast between compatible things? Keep a real correction or purposeful antithesis.",
    ),
    "service-tail": (
        r"\b(?:i hope (?:this|that) helps|(?:please )?(?:feel free to|don['’]t hesitate to) (?:reach out|ask|let me know)|(?:would you like me to|i can also) (?:turn this into|expand on (?:this|any of)|break this down further)|let me know if you(?:['’]d like| would like| have any (?:other |more )?questions))\b",
        "Does the ending solicit another turn or offer unrequested work after the answer is complete? Allow a necessary next action.",
    ),
    "bureaucratese": (
        r"\b(?:(?:facilitate|enable|drive|support) (?:the )?(?:effective |successful |ongoing )?(?:implementation|optimisation|optimization|utilisation|utilization|operationalisation|operationalization) of|(?:leverage|harness) (?:our |the )?(?:synergies|collective expertise|power of)|(?:a|an) (?:robust|holistic|comprehensive) (?:and (?:robust|holistic|comprehensive) )?(?:approach|framework|solution) to)\b",
        "Do abstract nouns and managerial verbs conceal who does what, for whom or by when?",
    ),
    "agency-dodge": (
        r"\b(?:mistakes were made|(?:some )?lessons (?:have been|will be|were) (?:learnt|learned)|(?:the )?(?:appropriate|necessary) (?:steps|measures|actions?) (?:have been|will be|were) taken|(?:we )?apologi[sz]e for any (?:confusion|inconvenience)(?: (?:this|that) may have caused)?)\b",
        "Does an apology or passive construction evade responsibility for a known act or avoid naming the remedy?",
    ),
    "stock-imagery": (
        r"\b(?:(?:a |the )?(?:rich|intricate|vibrant|complex) tapestry of|(?:delve|diving) (?:deep(?:er)? )?into (?:the )?(?:world|realm|intricacies|nuances|fascinating)|(?:a |as a )?(?:shining )?beacon of (?:hope|innovation|progress)|(?:navigate|navigating) (?:the |an )?(?:complex|ever[- ](?:changing|evolving)) (?:landscape|world) of|(?:stands?|serves?) as a testament to)\b",
        "Is borrowed imagery doing the work of an observation the writer has yet to make? Allow literal description.",
    ),
    "formulaic-cadence": (
        r"\b(?:no [\w’'-]{2,24}\. +no [\w’'-]{2,24}\. +just\b|the (?:result|takeaway|bottom line|catch|difference|answer)\? +(?:a |an |it['’]s |you |more |less |better |faster ))",
        "Does a repeated punchline, three-beat formula or rhetorical question substitute cadence for reasoning? Preserve deliberate rhythm.",
    ),
}


VARIANTS = {
    "claudism": [
        r"i(?:['’]d| would) (?:gently |respectfully )?(?:challenge|question) (?:the |that |your )(?:premise|framing|assumption)",
        r"i(?:['’]d| would) be (?:a little |a bit |slightly )?careful (?:with|about) (?:that|this|the) (?:framing|characteri[sz]ation)",
        r"there(?:['’]s| is) a (?:real|genuine|productive|interesting) tension here",
        r"the honest answer is (?:that )?it(?:['’]s| is) (?:complicated|nuanced)",
        r"(?:i (?:think|suspect) )?you(?:['’]re| are) (?:pointing (?:at|to)|getting at|putting your finger on) something (?:real|important)",
        r"(?:what|the thing) (?:strikes|interests) me (?:most )?(?:here|about this) is",
    ],
    "pooh-poohing": [
        r"(?:while )?i (?:hear you|understand your (?:concerns?|frustration|point))[,.;] (?:but |however,? )?(?:it(?:['’]s| is) (?:important|worth)|let['’]s|we (?:must|should))",
        r"(?:your|these) (?:concerns?|fears?) (?:is|are) (?:entirely |perfectly )?(?:understandable|valid|legitimate)[.;] (?:however,? |but )?(?:the reality|the situation|it) is (?:a (?:bit|little) )?more nuanced",
        r"(?:you(?:['’]re| are) )?(?:reading too much into (?:it|this|that)|making a mountain out of a molehill)",
    ],
    "waffle": [
        r"it(?:['’]s| is) worth (?:noting|mentioning|pointing out|bearing in mind)(?: that)?",
        r"(?:it|that|the answer) depends on (?:a (?:wide )?(?:range|variety|number) of|many different) factors(?=[.!?]|$)",
        r"(?:first(?: things first)?|to start with),? let['’]s (?:take a (?:step back|moment)|set the stage)",
        r"(?:let['’]s|allow me to) (?:break (?:this|that) down|unpack (?:this|that))",
    ],
    "hedge-stack": [
        r"it (?:may|might|could) be worth (?:considering|exploring|thinking about) whether",
        r"(?:there is|there['’]s) (?:perhaps |potentially )?some (?:possibility|chance) that (?:it|this|we|they) (?:could|might|may)",
    ],
    "pablum": [
        r"(?:the |its )?(?:implications|possibilities) are (?:both )?(?:profound and far[- ]reaching|vast and varied|virtually endless)",
        r"(?:it(?:['’]s| is) (?:important|essential|crucial) to |we (?:must|should) )?approach (?:this|the) (?:topic|subject|issue|question) with (?:both )?(?:care|sensitivity|empathy|nuance) and (?:nuance|respect|sensitivity|care|empathy)",
        r"(?:by )?working together,? we can (?:all )?(?:build|create|shape) a (?:better|brighter|more inclusive) (?:world|future|tomorrow)",
    ],
}


def cues(clean):
    for name, (pattern, question) in TESTS.items():
        for expr in [pattern, *(r"\b(?:" + s + r")\b" for s in VARIANTS.get(name, ()))]:
            for hit in re.finditer(expr, clean, re.I):
                a = hit.start() + len(hit[0]) - len(hit[0].lstrip())
                yield name, a, a + len(hit[0].strip()), question
