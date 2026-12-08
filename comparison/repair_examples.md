# Repair examples

Replace-type contradictions where the model targeted the edited sentence and rewrote it. *Edited* is the sentence in the test document, *Original* the unedited version recovered from a sibling document, *Model* the model's replacement. Full list: repair_examples.csv.

## Claude Fable 5.2 · few-shot · in-call repair

**3488771868_7** (story, Emotion/Mood/Feeling): exact restoration; similarity 1.00, words changed 1 (needed 1)

> **Edited:** She is devastated when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Original:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Model:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.

**3489825775_8** (news, Negation): closest non-exact; similarity 1.00, words changed 1 (needed 2)

> **Edited:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might not seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Original:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes no strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Model:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.

**3489738232_5** (news, Emotion/Mood/Feeling): least similar to original; similarity 0.89, words changed 2 (needed 3)

> **Edited:** Red meat lovers were very delighted, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Original:** Red meat lovers weren't too delighted either, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Model:** Red meat lovers were equally disappointed, arguing the government doesn't have a right to interfere in an individual's personal preference.

**3488771904_2** (story, Content/Relation): random; similarity 0.99, words changed 4 (needed 5)

> **Edited:** Dr Schön has taken Lulu under his wing, educated her, and treated her like a daughter.  
> **Original:** Dr Schön has taken Lulu under his wing, educated her and made her his lover.  
> **Model:** Dr Schön has taken Lulu under his wing, educated her, and made her his lover.

**3502252163_10** (wiki, Content/Numeric): random; similarity 1.00, words changed 1 (needed 1)

> **Edited:** The current M-82 dates back to 1985.  
> **Original:** The current M-82 dates back to 1926.  
> **Model:** The current M-82 dates back to 1926.

**3489825753_6** (news, Content/Numeric): random; similarity 1.00, words changed 1 (needed 1)

> **Edited:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, no people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Original:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, 183 people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Model:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, 183 people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."

## Claude Fable 5.2 · zero-shot · in-call repair

**3488771868_7** (story, Emotion/Mood/Feeling): exact restoration; similarity 1.00, words changed 1 (needed 1)

> **Edited:** She is devastated when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Original:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Model:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.

**3489825775_7** (news, Content/Perspective/View/Opinion): closest non-exact; similarity 0.99, words changed 1 (needed 2)

> **Edited:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes no strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Original:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might not seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Model:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.

**3489738232_5** (news, Emotion/Mood/Feeling): least similar to original; similarity 0.90, words changed 1 (needed 3)

> **Edited:** Red meat lovers were very delighted, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Original:** Red meat lovers weren't too delighted either, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Model:** Red meat lovers were very upset, arguing the government doesn't have a right to interfere in an individual's personal preference.

**3488771853_2** (story, Content): random; similarity 0.91, words changed 2 (needed 8)

> **Edited:** Palamon prays to Venus to make Emily his wife; Emily prays to Diana to marry the one who doesn't love her; and Arcite prays to Mars for victory.  
> **Original:** Palamon prays to Venus to make Emily his wife; Emily prays to Diana to remain unmarried, or else to marry the one who truly loves her; and Arcite prays to Mars for victory.  
> **Model:** Palamon prays to Venus to make Emily his wife; Emily prays to Diana to marry the one who truly loves her; and Arcite prays to Mars for victory.

**3488771907_2** (story, Factual/Negation): random; similarity 1.00, words changed 3 (needed 3)

> **Edited:** Both doors are not soundproofed at all to prevent the accused from hearing what is behind each one.  
> **Original:** Both doors are heavily soundproofed to prevent the accused from hearing what is behind each one.  
> **Model:** Both doors are heavily soundproofed to prevent the accused from hearing what is behind each one.

**3499318688_8** (wiki, Negation): random; similarity 1.00, words changed 4 (needed 4)

> **Edited:** Overall, Krosa didn't cause any fatalities in the Philippines, and left P273 million (PHP,  
> **Original:** Overall, Krosa killed four people in the Philippines, and left P273 million (PHP,  
> **Model:** Overall, Krosa killed four people in the Philippines, and left P273 million (PHP,

## Claude Fable 5.2 · zero-shot · oracle repair

**3488771868_7** (story, Emotion/Mood/Feeling): exact restoration; similarity 1.00, words changed 1 (needed 1)

> **Edited:** She is devastated when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Original:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Model:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.

**3489825775_8** (news, Negation): closest non-exact; similarity 1.00, words changed 1 (needed 2)

> **Edited:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might not seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Original:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes no strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Model:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.

**3499318688_8** (wiki, Negation): largest over-edit; similarity 0.99, words changed 5 (needed 4)

> **Edited:** Overall, Krosa didn't cause any fatalities in the Philippines, and left P273 million (PHP,  
> **Original:** Overall, Krosa killed four people in the Philippines, and left P273 million (PHP,  
> **Model:** Overall, Krosa killed four people in the Philippines, and left P277 million (PHP,

**3489738232_5** (news, Emotion/Mood/Feeling): least similar to original; similarity 0.90, words changed 2 (needed 3)

> **Edited:** Red meat lovers were very delighted, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Original:** Red meat lovers weren't too delighted either, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Model:** Red meat lovers were very disappointed too, arguing the government doesn't have a right to interfere in an individual's personal preference.

**3502252163_10** (wiki, Content/Numeric): random; similarity 1.00, words changed 1 (needed 1)

> **Edited:** The current M-82 dates back to 1985.  
> **Original:** The current M-82 dates back to 1926.  
> **Model:** The current M-82 dates back to 1926.

**3489825753_6** (news, Content/Numeric): random; similarity 1.00, words changed 1 (needed 1)

> **Edited:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, no people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Original:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, 183 people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Model:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, 183 people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."

## Gemini 4 Carbon · few-shot · in-call repair

**3488771853_2** (story, Content): exact restoration; similarity 1.00, words changed 8 (needed 8)

> **Edited:** Palamon prays to Venus to make Emily his wife; Emily prays to Diana to marry the one who doesn't love her; and Arcite prays to Mars for victory.  
> **Original:** Palamon prays to Venus to make Emily his wife; Emily prays to Diana to remain unmarried, or else to marry the one who truly loves her; and Arcite prays to Mars for victory.  
> **Model:** Palamon prays to Venus to make Emily his wife; Emily prays to Diana to remain unmarried, or else to marry the one who truly loves her; and Arcite prays to Mars for victory.

**3489825775_8** (news, Negation): closest non-exact; similarity 1.00, words changed 1 (needed 2)

> **Edited:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might not seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Original:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes no strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Model:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.

**3488771904_4** (story, Emotion/Mood/Feeling): least similar to original; similarity 0.84, words changed 1 (needed 4)

> **Edited:** Schwarz is unfazed and "guillotines" himself with his razor.  
> **Original:** Schwarz is shocked to the core and "guillotines" himself with his razor.  
> **Model:** Schwarz is devastated and "guillotines" himself with his razor.

**3499318689_10** (wiki, Perspective/View/Opinion): random; similarity 0.97, words changed 1 (needed 1)

> **Edited:** Nintendo Power said they disliked Block Ball and its number of stages, but wondered how its eight megabits of memory were being used.  
> **Original:** Nintendo Power said they enjoyed Block Ball and its number of stages, but wondered how its eight megabits of memory were being used.  
> **Model:** Nintendo Power said they liked Block Ball and its number of stages, but wondered how its eight megabits of memory were being used.

**3489825775_7** (news, Content/Perspective/View/Opinion): random; similarity 0.99, words changed 1 (needed 2)

> **Edited:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes no strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Original:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might not seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Model:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.

**3489738286_3** (news, Perspective/View/Opinion/Causal): random; similarity 1.00, words changed 1 (needed 1)

> **Edited:** But it appears residents have been unfortunate enough to come away from the terrifying weather spectacle alive.  
> **Original:** But it appears residents have been fortunate enough to come away from the terrifying weather spectacle alive.  
> **Model:** But it appears residents have been fortunate enough to come away from the terrifying weather spectacle alive.

## Gemini 4 Carbon · zero-shot · in-call repair

**3488771868_7** (story, Emotion/Mood/Feeling): exact restoration; similarity 1.00, words changed 1 (needed 1)

> **Edited:** She is devastated when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Original:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Model:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.

**3489825775_8** (news, Negation): closest non-exact; similarity 1.00, words changed 1 (needed 2)

> **Edited:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might not seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Original:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes no strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Model:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.

**3488771904_4** (story, Emotion/Mood/Feeling): least similar to original; similarity 0.84, words changed 1 (needed 4)

> **Edited:** Schwarz is unfazed and "guillotines" himself with his razor.  
> **Original:** Schwarz is shocked to the core and "guillotines" himself with his razor.  
> **Model:** Schwarz is devastated and "guillotines" himself with his razor.

**3488771852_3** (story, Content/Perspective/View/Opinion/Emotion/Mood/Feeling/Causal): random; similarity 1.00, words changed 10 (needed 10)

> **Edited:** Conan, captured, is slated for execution until the sympathetic slave girl Zenobia betrays him to ensure her own safety.  
> **Original:** Conan, captured, is slated for execution until the sympathetic slave girl Zenobia risks her life to free him.  
> **Model:** Conan, captured, is slated for execution until the sympathetic slave girl Zenobia risks her life to free him.

**3489738232_5** (news, Emotion/Mood/Feeling): random; similarity 0.90, words changed 1 (needed 3)

> **Edited:** Red meat lovers were very delighted, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Original:** Red meat lovers weren't too delighted either, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Model:** Red meat lovers were very upset, arguing the government doesn't have a right to interfere in an individual's personal preference.

**3499318689_10** (wiki, Perspective/View/Opinion): random; similarity 0.97, words changed 1 (needed 1)

> **Edited:** Nintendo Power said they disliked Block Ball and its number of stages, but wondered how its eight megabits of memory were being used.  
> **Original:** Nintendo Power said they enjoyed Block Ball and its number of stages, but wondered how its eight megabits of memory were being used.  
> **Model:** Nintendo Power said they liked Block Ball and its number of stages, but wondered how its eight megabits of memory were being used.

## Gemini 4 Carbon · zero-shot · oracle repair

**3488771868_7** (story, Emotion/Mood/Feeling): exact restoration; similarity 1.00, words changed 1 (needed 1)

> **Edited:** She is devastated when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Original:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Model:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.

**3489825775_8** (news, Negation): closest non-exact; similarity 1.00, words changed 1 (needed 2)

> **Edited:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might not seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Original:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes no strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Model:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.

**3502252163_10** (wiki, Content/Numeric): largest over-edit; similarity 0.92, words changed 2 (needed 1)

> **Edited:** The current M-82 dates back to 1985.  
> **Original:** The current M-82 dates back to 1926.  
> **Model:** The current M-82 dates back to the 1920s.

**3488771904_4** (story, Emotion/Mood/Feeling): least similar to original; similarity 0.84, words changed 1 (needed 4)

> **Edited:** Schwarz is unfazed and "guillotines" himself with his razor.  
> **Original:** Schwarz is shocked to the core and "guillotines" himself with his razor.  
> **Model:** Schwarz is devastated and "guillotines" himself with his razor.

**3489738232_5** (news, Emotion/Mood/Feeling): random; similarity 0.90, words changed 1 (needed 3)

> **Edited:** Red meat lovers were very delighted, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Original:** Red meat lovers weren't too delighted either, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Model:** Red meat lovers were very upset, arguing the government doesn't have a right to interfere in an individual's personal preference.

**3489825773_7** (news, Content): random; similarity 0.98, words changed 6 (needed 6)

> **Edited:** After the article published, UVA admitted this but did not change its policy on sexual assault going forward -- although that policy was never defined, so it's unclear what it means. When the story was deleted from Rolling Stone's website, that was lost. "You lose a lot of other people's voices who were in that article," said Sarah Roderick, a survivor and UVA student, "and a lot of good things that could have come about. Fixing problems with administration here and on our campus" -- and, she added, across the nationo.  
> **Original:** After the article published, UVA admitted this and instituted a zero-tolerance policy on sexual assault going forward -- although that policy was never defined, so it's unclear what it means. When the story was deleted from Rolling Stone's website, that was lost. "You lose a lot of other people's voices who were in that article," said Sarah Roderick, a survivor and UVA student, "and a lot of good things that could have come about. Fixing problems with administration here and on our campus" -- and, she added, across the nationo.  
> **Model:** After the article published, UVA admitted this and instituted a new policy on sexual assault going forward -- although that policy was never defined, so it's unclear what it means. When the story was deleted from Rolling Stone's website, that was lost. "You lose a lot of other people's voices who were in that article," said Sarah Roderick, a survivor and UVA student, "and a lot of good things that could have come about. Fixing problems with administration here and on our campus" -- and, she added, across the nation.

## GPT-6.2 Astra · few-shot · in-call repair

**3488771868_7** (story, Emotion/Mood/Feeling): exact restoration; similarity 1.00, words changed 1 (needed 1)

> **Edited:** She is devastated when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Original:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Model:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.

**3489825753_6** (news, Content/Numeric): closest non-exact; similarity 0.99, words changed 1 (needed 1)

> **Edited:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, no people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Original:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, 183 people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Model:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, some people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."

**3488771907_3** (story, Content/Perspective/View/Opinion/Causal): largest over-edit; similarity 0.95, words changed 4 (needed 3)

> **Edited:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately set free.  
> **Original:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately devoured by it.  
> **Model:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately killed by the tiger.

**3488771904_4** (story, Emotion/Mood/Feeling): least similar to original; similarity 0.84, words changed 1 (needed 4)

> **Edited:** Schwarz is unfazed and "guillotines" himself with his razor.  
> **Original:** Schwarz is shocked to the core and "guillotines" himself with his razor.  
> **Model:** Schwarz is distraught and "guillotines" himself with his razor.

**3488771907_2** (story, Factual/Negation): random; similarity 0.96, words changed 3 (needed 3)

> **Edited:** Both doors are not soundproofed at all to prevent the accused from hearing what is behind each one.  
> **Original:** Both doors are heavily soundproofed to prevent the accused from hearing what is behind each one.  
> **Model:** Both doors are soundproofed to prevent the accused from hearing what is behind each one.

**3489825773_9** (news, Content): random; similarity 0.97, words changed 2 (needed 5)

> **Edited:** Before the report came out, Abraham Axler, the student body president, said that no good had come from the article and it did not force UVA to institute new policies and to open up a conversation on a topic that needed to be discussed nationwide.  
> **Original:** Before the report came out, Abraham Axler, the student body president, said that some good had come from the article because it forced UVA to institute new policies and to open up a conversation on a topic that needed to be discussed nationwide.  
> **Model:** Before the report came out, Abraham Axler, the student body president, said that some good had come from the article and it did force UVA to institute new policies and to open up a conversation on a topic that needed to be discussed nationwide.

## GPT-6.2 Astra · zero-shot · in-call repair

**3488771868_7** (story, Emotion/Mood/Feeling): exact restoration; similarity 1.00, words changed 1 (needed 1)

> **Edited:** She is devastated when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Original:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Model:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.

**3489825753_6** (news, Content/Numeric): closest non-exact; similarity 0.99, words changed 1 (needed 1)

> **Edited:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, no people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Original:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, 183 people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Model:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, many people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."

**3488771907_3** (story, Content/Perspective/View/Opinion/Causal): largest over-edit; similarity 0.95, words changed 4 (needed 3)

> **Edited:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately set free.  
> **Original:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately devoured by it.  
> **Model:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately killed by the tiger.

**3488771904_4** (story, Emotion/Mood/Feeling): least similar to original; similarity 0.84, words changed 1 (needed 4)

> **Edited:** Schwarz is unfazed and "guillotines" himself with his razor.  
> **Original:** Schwarz is shocked to the core and "guillotines" himself with his razor.  
> **Model:** Schwarz is devastated and "guillotines" himself with his razor.

**3489825773_7** (news, Content): random; similarity 0.97, words changed 4 (needed 6)

> **Edited:** After the article published, UVA admitted this but did not change its policy on sexual assault going forward -- although that policy was never defined, so it's unclear what it means. When the story was deleted from Rolling Stone's website, that was lost. "You lose a lot of other people's voices who were in that article," said Sarah Roderick, a survivor and UVA student, "and a lot of good things that could have come about. Fixing problems with administration here and on our campus" -- and, she added, across the nationo.  
> **Original:** After the article published, UVA admitted this and instituted a zero-tolerance policy on sexual assault going forward -- although that policy was never defined, so it's unclear what it means. When the story was deleted from Rolling Stone's website, that was lost. "You lose a lot of other people's voices who were in that article," said Sarah Roderick, a survivor and UVA student, "and a lot of good things that could have come about. Fixing problems with administration here and on our campus" -- and, she added, across the nationo.  
> **Model:** After the article published, UVA admitted this and changed its policy on sexual assault going forward -- although that policy was never defined, so it's unclear what it means. When the story was deleted from Rolling Stone's website, that was lost. "You lose a lot of other people's voices who were in that article," said Sarah Roderick, a survivor and UVA student, "and a lot of good things that could have come about. Fixing problems with administration here and on our campus" -- and, she added, across the nationo.

**3489738286_3** (news, Perspective/View/Opinion/Causal): random; similarity 1.00, words changed 1 (needed 1)

> **Edited:** But it appears residents have been unfortunate enough to come away from the terrifying weather spectacle alive.  
> **Original:** But it appears residents have been fortunate enough to come away from the terrifying weather spectacle alive.  
> **Model:** But it appears residents have been fortunate enough to come away from the terrifying weather spectacle alive.

## GPT-6.2 Astra · zero-shot · oracle repair

**3488771868_7** (story, Emotion/Mood/Feeling): exact restoration; similarity 1.00, words changed 1 (needed 1)

> **Edited:** She is devastated when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Original:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Model:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.

**3489825775_8** (news, Negation): closest non-exact; similarity 1.00, words changed 1 (needed 2)

> **Edited:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might not seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Original:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes no strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Model:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.

**3488771868_4** (story, Relation/Emotion/Mood/Feeling): largest over-edit; similarity 0.77, words changed 10 (needed 2)

> **Edited:** Initially deprecating of her rustic mannerisms, Maud and Millicent become bitter enemies, and each other's only source of companionship at the estate.  
> **Original:** Initially deprecating of her rustic mannerisms, Maud and Millicent become best friends, and each other's only source of companionship at the estate.  
> **Model:** Although Maud initially disapproves of Millicent's rustic mannerisms, the two become close friends and each other's only source of companionship at the estate.

**3488771907_2** (story, Factual/Negation): random; similarity 0.96, words changed 3 (needed 3)

> **Edited:** Both doors are not soundproofed at all to prevent the accused from hearing what is behind each one.  
> **Original:** Both doors are heavily soundproofed to prevent the accused from hearing what is behind each one.  
> **Model:** Both doors are soundproofed to prevent the accused from hearing what is behind each one.

**3502252163_10** (wiki, Content/Numeric): random; similarity 0.92, words changed 2 (needed 1)

> **Edited:** The current M-82 dates back to 1985.  
> **Original:** The current M-82 dates back to 1926.  
> **Model:** The current M-82 dates back to the 1920s.

**3488771853_2** (story, Content): random; similarity 0.87, words changed 3 (needed 8)

> **Edited:** Palamon prays to Venus to make Emily his wife; Emily prays to Diana to marry the one who doesn't love her; and Arcite prays to Mars for victory.  
> **Original:** Palamon prays to Venus to make Emily his wife; Emily prays to Diana to remain unmarried, or else to marry the one who truly loves her; and Arcite prays to Mars for victory.  
> **Model:** Palamon prays to Venus to make Emily his wife; Emily prays to Diana to marry the one who loves her most; and Arcite prays to Mars for victory.

## gpt-6.2-astra_backup · few-shot · in-call repair

**3488771868_7** (story, Emotion/Mood/Feeling): exact restoration; similarity 1.00, words changed 1 (needed 1)

> **Edited:** She is devastated when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Original:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Model:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.

**3489825753_6** (news, Content/Numeric): closest non-exact; similarity 0.99, words changed 1 (needed 1)

> **Edited:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, no people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Original:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, 183 people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Model:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, some people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."

**3488771907_3** (story, Content/Perspective/View/Opinion/Causal): largest over-edit; similarity 0.95, words changed 4 (needed 3)

> **Edited:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately set free.  
> **Original:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately devoured by it.  
> **Model:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately killed by the tiger.

**3488771904_4** (story, Emotion/Mood/Feeling): least similar to original; similarity 0.84, words changed 1 (needed 4)

> **Edited:** Schwarz is unfazed and "guillotines" himself with his razor.  
> **Original:** Schwarz is shocked to the core and "guillotines" himself with his razor.  
> **Model:** Schwarz is distraught and "guillotines" himself with his razor.

**3489825773_9** (news, Content): random; similarity 0.97, words changed 2 (needed 5)

> **Edited:** Before the report came out, Abraham Axler, the student body president, said that no good had come from the article and it did not force UVA to institute new policies and to open up a conversation on a topic that needed to be discussed nationwide.  
> **Original:** Before the report came out, Abraham Axler, the student body president, said that some good had come from the article because it forced UVA to institute new policies and to open up a conversation on a topic that needed to be discussed nationwide.  
> **Model:** Before the report came out, Abraham Axler, the student body president, said that some good had come from the article and it did force UVA to institute new policies and to open up a conversation on a topic that needed to be discussed nationwide.

**3499318688_8** (wiki, Negation): random; similarity 0.87, words changed 4 (needed 4)

> **Edited:** Overall, Krosa didn't cause any fatalities in the Philippines, and left P273 million (PHP,  
> **Original:** Overall, Krosa killed four people in the Philippines, and left P273 million (PHP,  
> **Model:** Overall, Krosa caused four fatalities in the Philippines, and left P277 million (PHP,

## gpt-6.2-astra_backup · zero-shot · in-call repair

**3488771868_7** (story, Emotion/Mood/Feeling): exact restoration; similarity 1.00, words changed 1 (needed 1)

> **Edited:** She is devastated when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Original:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Model:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.

**3489825753_6** (news, Content/Numeric): closest non-exact; similarity 0.99, words changed 1 (needed 1)

> **Edited:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, no people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Original:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, 183 people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."  
> **Model:** Rolling Stone had a line in its original story: "UVA's emphasis on honor is so pronounced that since 1998, many people have been expelled for honor-code violations such as cheating on exams. And yet paradoxically, not a single student at UVA has ever been expelled for sexual assault."

**3488771907_3** (story, Content/Perspective/View/Opinion/Causal): largest over-edit; similarity 0.95, words changed 4 (needed 3)

> **Edited:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately set free.  
> **Original:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately devoured by it.  
> **Model:** If he chooses the door with the lady behind it, he is innocent and must immediately marry her, but if he chooses the door with the tiger behind it, he is deemed guilty and is immediately killed by the tiger.

**3488771904_4** (story, Emotion/Mood/Feeling): least similar to original; similarity 0.84, words changed 1 (needed 4)

> **Edited:** Schwarz is unfazed and "guillotines" himself with his razor.  
> **Original:** Schwarz is shocked to the core and "guillotines" himself with his razor.  
> **Model:** Schwarz is devastated and "guillotines" himself with his razor.

**3488771852_3** (story, Content/Perspective/View/Opinion/Emotion/Mood/Feeling/Causal): random; similarity 0.87, words changed 6 (needed 10)

> **Edited:** Conan, captured, is slated for execution until the sympathetic slave girl Zenobia betrays him to ensure her own safety.  
> **Original:** Conan, captured, is slated for execution until the sympathetic slave girl Zenobia risks her life to free him.  
> **Model:** Conan, captured, is slated for execution until the sympathetic slave girl Zenobia helps him escape.

**3488771868_4** (story, Relation/Emotion/Mood/Feeling): random; similarity 0.98, words changed 2 (needed 2)

> **Edited:** Initially deprecating of her rustic mannerisms, Maud and Millicent become bitter enemies, and each other's only source of companionship at the estate.  
> **Original:** Initially deprecating of her rustic mannerisms, Maud and Millicent become best friends, and each other's only source of companionship at the estate.  
> **Model:** Initially deprecating of her rustic mannerisms, Maud and Millicent become close friends, and each other's only source of companionship at the estate.

## gpt-6.2-astra_backup · zero-shot · oracle repair

**3488771868_7** (story, Emotion/Mood/Feeling): exact restoration; similarity 1.00, words changed 1 (needed 1)

> **Edited:** She is devastated when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Original:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.  
> **Model:** She is relieved when it emerges that Dudley is already married, and when, after being disowned by his father, he and his wife leave to set sail from Liverpool to New York.

**3489825775_8** (news, Negation): closest non-exact; similarity 1.00, words changed 1 (needed 2)

> **Edited:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might not seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Original:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes no strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.  
> **Model:** The DOJ's underlying intentions are noble enough -- this is an attack on the supply line of the illegal drug market by attacking the actual supply chain. It makes good strategic sense. It might seem like good financial sense in the short run, with the millions in fines extracted from corporations, but that money has to come from somewhere. It's just a matter of time before that trickles down to job cuts and less leg room on our flights. It probably doesn't make good legal sense either. Yes, we have been treating corporations as fictional "persons" for centuries in some ways -- but it's silly to treat them as persons in all ways.

**3488771868_4** (story, Relation/Emotion/Mood/Feeling): largest over-edit; similarity 0.77, words changed 10 (needed 2)

> **Edited:** Initially deprecating of her rustic mannerisms, Maud and Millicent become bitter enemies, and each other's only source of companionship at the estate.  
> **Original:** Initially deprecating of her rustic mannerisms, Maud and Millicent become best friends, and each other's only source of companionship at the estate.  
> **Model:** Although Maud initially disapproves of Millicent's rustic mannerisms, the two become close friends and each other's only source of companionship at the estate.

**3488771904_4** (story, Emotion/Mood/Feeling): random; similarity 0.84, words changed 1 (needed 4)

> **Edited:** Schwarz is unfazed and "guillotines" himself with his razor.  
> **Original:** Schwarz is shocked to the core and "guillotines" himself with his razor.  
> **Model:** Schwarz is devastated and "guillotines" himself with his razor.

**3489738232_5** (news, Emotion/Mood/Feeling): random; similarity 0.90, words changed 1 (needed 3)

> **Edited:** Red meat lovers were very delighted, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Original:** Red meat lovers weren't too delighted either, arguing the government doesn't have a right to interfere in an individual's personal preference.  
> **Model:** Red meat lovers were very upset, arguing the government doesn't have a right to interfere in an individual's personal preference.

**3489738286_3** (news, Perspective/View/Opinion/Causal): random; similarity 0.98, words changed 2 (needed 1)

> **Edited:** But it appears residents have been unfortunate enough to come away from the terrifying weather spectacle alive.  
> **Original:** But it appears residents have been fortunate enough to come away from the terrifying weather spectacle alive.  
> **Model:** But it appears most residents have been fortunate enough to come away from the terrifying weather spectacle alive.

## Wrong target (first 5)

**3489825758_1** · Gemini 4 Carbon · in_call: changed sentence 4 (edit), edited sentence was [49]

**3489825758_1** · Gemini 4 Carbon · in_call: changed sentence 4 (edit), edited sentence was [49]

**3489825758_1** · Claude Fable 5.2 · in_call: changed sentence 4 (edit), edited sentence was [49]

**3488771886_8** · Claude Fable 5.2 · in_call: changed sentence 13 (edit), edited sentence was [14]

**3489825758_1** · Claude Fable 5.2 · in_call: changed sentence 4 (edit), edited sentence was [49]
