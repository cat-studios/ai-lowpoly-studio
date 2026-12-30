"""
Skits: the writer. An idea (or none) -> a story for `skit_story.mend`. Whatever writes everything else (llm.py) writes this too.

What a small model can and can't do was tried out (gemma3:12b, 2026-12-30). Asked for ideas it writes the same six, asked for a plan it writes an
essay, its own endings stop anywhere, and as a judge it can't tell a good one from a bad one. It is good at small exact details, and at telling
a joke that works again about something else. So the jokes are built by hand, SITUATIONS below, and the AI plays them:

    no idea         code puts a thing into a situation of human life; the AI finds words that only fit this thing for the {blanks}
    the user's idea the AI chooses the situations whose last line fits and tells them again, a new line for every old one; code throws out
                    what breaks a rule
    then            the sketches play against each other. A cold reader (only for the user's idea) names what doesn't follow in the best one; then
                    the next one is read. None that follows = "weak" and "why"
    pictures        by code, from the sketch: scenes, views, light, poses, things. The AI adds a face for each line, title, song and size
"""
import random
import re

import llm
import skit_story as S
import story_editor

ENGINES, DRAFTS = 3, 2                  # joke engines a run; for the user's idea: tries of each situation
READ = 3                                # so many of them are read at most, to find one that follows
BROKEN = .4                             # weak = more of the lines than this don't follow. The reader of story_editor is strict with jokes: a good skit had .29, bad ones .46 and .69
TRIES = 3                               # of one question: the graphics card is shared, and an answer may be no JSON

THINGS = """alarm clock, armchair, backpack, balloon, bathtub, blanket, book, bucket, cactus, cake, calendar, camera, candle, carpet, chair, cheese, cushion,
duck, egg, fridge, garden gnome, guitar, hairdryer, kettle, key, lamp, mailbox, microwave, mirror, mug, phone, piano, pigeon, piggy bank, pillow, pizza,
plunger, printer, pumpkin, radio, robot, rubber duck, scarecrow, shoe, snowman, sofa, stapler, suitcase, teapot, teddy bear, television, toaster, toilet,
traffic cone, trash can, trophy, vacuum cleaner, watering can""".replace("\n", " ").split(", ")

# A block: engine, what the thing does; six steps; the last line, a fact that was true all along. A step: [place, light], lines of a (the calm one) and
# b (the happy one), (event of S.EVENTS, comes before the next line), {a blank as it stands | what may stand there for another thing}.
# Without a or b in front: what somebody does. To add a situation, add a block
SITUATIONS = """
person: wants a divorce
[living room, day] b: These are divorce papers. / a: Which of us is it married to?
b: Both. / a: That explains the mood. (shake)
b: It has a lawyer! / a: Who? / b: {The big lamp|another thing in this home that would be on its side}!
b: It wants half of {the bedroom|a place or thing in this home that it would want}. / a: Give it your half.
[living room, evening] b: Can't we talk about it? / a: It only talks through the lawyer now.
[hallway, day] b waves for a long time, and it doesn't turn round (fly_off) / b: Do we get to see it? / a: Only {on birthdays|when people have to do with such a thing, rarely}.
a: You're in the papers too. Every second weekend.
person: has retired
[living room, day] b: It has retired! As of today! / a: Retired from what?
b: From {everything|the work it does all day}. There was a speech. / a: How long was it? / b: {One word|what the shortest speech of this thing would be, its noise}. (confetti)
[kitchen, day] b: I'm doing its job now! / a: I can see that. Please stop.
b does its job with her whole body, and it watches / b: It has remarks. / a: So do I.
[living room, evening] b: It's back! As a consultant! / a: What does that cost? / b: Forty an hour.
a: Then I'm retiring too. / b: You can't just retire.
b: You have to work first.
person: is on trial
[office, day] a: It happened on Tuesday, at nine fourteen. / b: My client was asleep.
a: It was seen in the kitchen. / b: My client was only there {to rest|what innocent thing it says it did there, 'to ...'}. (shake)
a: I call my witness. / b: Who is it? / a: You.
b: It was dark, and {the cake was gone|the crime: what happened to a food}. / a: Nobody mentioned a cake.
b is frozen, nobody says a word (look)
a: It's free to go. / b: That's good. That's good.
b: How many years would that have been?
person: is being fired, gently
[office, day] a: This isn't easy for us. / b: I can't look.
b: It was never {late|a thing that this thing never did wrong, one adjective}. Not once in nine years! / a: That's in its file.
a: It's not about you. It's about money. (shake) / b: We have no money?
b: These are its things. / a: That's a very small box. (appear)
b: My reference for it says it's {a bit cold|an honest small fault of this thing}. / a: Honest. Good.
[hallway, evening] it goes and doesn't turn round (fly_off) / b: Where will it go now? / a: I got a letter about that.
a: From Monday, it's my boss.
person: has a birthday, and they forgot
[living room, evening] b: It's so quiet today. / a: What's the date?
a: It's its birthday. / b: Nobody move. I'll find a present!
b: Here! I wrapped {its sponge|a part of it, or something that always lies beside it}! / a: That was already its own.
b: The whole crowd sings now! / a: The crowd is you. (confetti)
b: Make a wish! (lights_off) / a: What did it wish for?
it is quiet for a long time (lights_on) / a: {Silence|what this thing would really want, one or two words}, apparently. / b: When is yours, by the way?
a: Last Tuesday.
person: left a goodbye letter
[living room, day] b: It's gone! There's only a letter! / a: Read it. / b: I can't. You read it.
a: Reason one is {how you hold it|what b always does to such a thing, 'how you ...'}. / b: And reason two?
a: The same, but at night. / b: Is there anything about you?
a: No. / a folds the letter very small
[garden, night] b: Come home! {I'll clean you every day|what b promises to do better with this thing, 'I'll ...'}! (rain) / a: It can hear you. That's the problem.
[hallway, night] b: It's here! It was only outside for air! (appear) / a: Then we can throw the letter away. / b: No, I'll keep it. Wait.
b: This is your handwriting.
person: is house hunting
[living room, day] b: It hides brochures. / a: What's wrong with this house?
b: There's a list. I'm number one to four. / a: Who is number five? / b: Me again, but {at night|when b is even worse for this thing}.
[street, day] a: What did it say about the first one? / b: {Bad light|what this thing would not like in a new home}. (shake)
b: It loves the second one! / a: Small, quiet, no you. I love it too.
a: How can it pay for that? / b: It saved up. Since we got it.
[living room, evening] b: It signed! Where will we live now? / a: Let me see the address.
a: It bought this one. We have until Friday.
person: gives them marks out of ten
[kitchen, day] a: I got a six point three. / b: I got a two! Out of ten!
b: I'll try harder today! / a: It has just taken off {half a point|a tiny amount}.
a: What did I do wrong? / b: It only says {the third of May|an exact day or occasion on which a did something to this thing}.
b: Look, here are all the old marks! (appear) / a: Nobody ever got a ten.
b: We did! Once! A whole week of tens! / a: What did we do right that week?
b: I don't remember anything. / a: Show me the date.
a: That week, we were away.
person: sees a therapist
[living room, day] b: It has its appointment today. / a: What does it talk about? / b: Us.
b: It learned to say no. / a: To what? / b: To you. (shake)
a: But I need it to {hold my coat|what this thing is there for}. / b: It has boundaries now.
b: We should come along next time. / a: I'm fine.
[office, day] a: I'm fine. / b: You've said that for an hour.
b: He's still writing. / a: Tell him I'm fine.
a: It's cured. We go twice a week now.
person: is in love
[living room, day] b: It stands closer to the window every day. / a: It's in love. (hearts)
a: With whom? / b: The same model. {The house across the street|where another one of its kind lives}!
b: I help it with the letters! / a: That's why they {smell of soap|what a letter from this thing has that no other letter has}.
[hallway, night] b: It should have been home at ten. / a: I'm not waiting. I like this chair.
b: It's back! How was it? (roll_in) / a: It's smiling. Leave it alone.
a: It's nice that it has somebody. / b: There's somebody at the door!
b: They're all moving in. She has nine children.
offers: is on strike
[kitchen, day] b: It has stopped working! / a: What does it want? / b: There's a list. Three points.
b: Point one is {Sundays off|what this thing would want most to stop doing, or a time off}. / a: No. / b: Point two is respect.
a: Maybe. / b: What's point three? / a turns the page round
b: Now the others have joined! (lights_off) / a: That was {the lamp|another thing in this home that works with electricity}. I trusted it.
[kitchen, dark] a: Points one and two. My last offer. / b: It says all three.
a: Fine. All three. / b: It works again! (lights_on)
a: Point three was you.
offers: wants a raise
[living room, day] b: It wants more money. / a: It doesn't get any money.
b: That's what it said! / a: How much? / b: {Eleven forty|an odd, exact sum of money} an hour.
a: What did it do all year? / b: It kept notes. You're asleep in all of them.
a: Tell it that {we value it|empty praise for exactly this thing, a short sentence}. / b: It wants that in writing. (shake)
b: I sold {my bike|something b loved, that has to do with this thing or not at all}. / a: Then it has to be happy now.
[living room, evening] a: It earns more than I do. / b: It's also hiring!
b: It's looking for a cleaner. It asked about you.
offers: was sold to the neighbours
[living room, day] b: Where is it? / a: I sold it. Next door. / b: For how much?
a: Twelve. / b: Only twelve? It can hear you!
[living room, evening] they both look at the empty place / a: I'm not looking at it. / b: You're looking at it.
b: I hear it through the wall. It sounds {happy|how this thing sounds when it's fine, one adjective}. / a: It was never happy here.
[street, night] a: I'd like it back. / b: They want four hundred!
[living room, night] b: It's home! (appear) / b: Where did you get four hundred?
a: You sleep on the floor now.
offers: has a lawyer
[office, day] a: It's suing us. / b: For what? / a: Three incidents. With dates.
a: The second of June. {I dropped it|what a did to this thing, 'I ...', and it wasn't nice}. / b: You said that was the wind!
b: And what's the second one? / a: What I call it when we're alone.
a: Offer it twenty. / b: It says forty. (shake) / a sighs
b: Sixty. It heard you sigh. / a: Fine. Sixty.
a: Who tells it about lawyers? / b is very quiet and looks away
b: I get ten percent.
offers: wants an apology in writing
[living room, day] b: It wants an apology. In writing. / a: I wrote sorry.
b: It came back. With corrections. / a: How do you correct sorry?
b: Mine has nine pages! / a: They're all about you.
[street, day] b: Now you have to read it out loud. / a: Dear neighbors. {I am a bad person|a confession of what a did to such a thing, 'I ...'}.
b: Somebody is crying! It forgives us! (hearts) / a: Good. It's cold.
[living room, evening] a: What did we do to it, anyway? / b: I thought you knew! / a: Read me the letter again.
b: It says: to the people next door.
offers: was kidnapped
[living room, day] b: They took it! They want five hundred! / a: Offer them four.
b: Four hundred? / a: Four.
b: They wrote back! They'll take the four! / a: That was quick.
b: They ask {if it's always like this|what a kidnapper asks who has to live with exactly this thing, 'if ... ' or 'how ...'}. / a: Don't answer that.
b: Now they don't want money. They want to {sleep|what this thing doesn't let them do}. / a: Wait one more night.
[hallway, night] b: It's back! And there's money with it! (appear) / a: How much? / b: Eighty!
a: Leave the door open tonight.
offers: wants to buy b
[living room, day] b: It made an offer for me! / a: How much?
b: Three hundred! / a: That's an insult. / b: Thank you!
a: I want six. / b: You're selling me? / a: I'm listening.
b: Tell it what I'm good at! (shake) / a: She's {warm|one good adjective about a person, the kind that this thing would like}.
b: That's all? / a: She's also loud, but I'd tell it later.
[living room, evening] b: We have a contract! Six hundred! / a: Let me read the small print.
a: That's what I have to pay. I paid.
offers: is their landlord
[living room, day] a: The rent is overdue. / b: Since when is it our landlord?
a: Since you signed something. / b: I thought it was {a birthday card|a paper that b could mix up with a contract, that fits this thing}!
b: There are new rules. No {singing after eight|an activity of b that this thing can't stand}. / a: That one has your name on it.
a: {The heating|a part of the home that has to do with this thing} is broken. / b: It says that's your job. Page four.
[hallway, day] a: We have to be out by Friday. (open) / b: But who will live here then?
b: It says they're quiet. No visitors. No opinions. / a: I've met them.
a: They're chairs.
belief: is a spy
[living room, day] b: Don't talk. It's listening. / a: Who would want to know?
b: It knows what I did in March! / a: Everybody knows what you did in March.
b: Let's test it. I'll tell it something false. / a: Tell it that {you can cook|a skill that b doesn't have}.
[street, day] b: Three people asked me about it! / a: So it works.
[living room, night] b: Who do you work for? (shake) / b: It won't talk!
b: We have to throw it out! / a: That would be a pity. It's good.
a: I know. I pay it by the week.
belief: is expecting
[living room, day] b: It's expecting! / a: Expecting what? / b: A little one!
b: It's heavier, and it wants {pickles|a strange thing that exactly this thing would long for}. / a: I have that too.
b: It needs your side of the bed. / a: It always needed my side of the bed.
b: I have forty names! / a: I have one. / b: Which one? / a: No.
[bedroom, night] b: It's time! Breathe! (lights_off) / a: I am breathing. I was asleep.
b: It's here! It's so small! (lights_on) / a looks at it for a long time
a: It has the neighbor's nose.
belief: died in the night
[living room, day] a: I have bad news. It died in the night. / b: Did it say anything? / a: {A click|the last noise that such a thing makes}.
b: Say something nice about it. / a: It was always there. I never asked for that.
b: I have to tell the others. / a: Start with {the lamp|another thing in this home, one that is close to it}. It's sensitive.
b: It left me everything! / a: And me? / b: {The debts|what bad thing such a thing leaves behind}.
[garden, evening] b: Now verse eleven! (rain) / a: How many are there?
b: It moved! (shake) / a: It was only switched off. / b: It's alive!
a: Don't tell it what I said.
belief: is of royal blood
[living room, day] b: There's a sign on the bottom! / a: That's a number. / b: Kings have numbers!
b: We have to bow now! / a: I am bowing. This is how I bow.
b: It wants {the best place in the house|the place where exactly this thing would like to sit on a throne}. / a: That's my place. / b: That was your place.
b: Never turn your back on it! / a leaves the room backwards / a: I live here.
[hallway, day] b: A letter from the palace! It's invited! (open) / a: Is it just this one?
b: Of course! It's the only one! / a: There's a second page.
a: All nine thousand of them are invited.
belief: is a time machine
[living room, day] b: It's a time machine! / a: How fast is it? / b: One second per second!
b: Hold on to something! / a: To what? / b: {The handle|a part of this thing}! (shake)
a: Are we there yet? / b: That's not how time works!
[living room, night] they travel all night (lights_off) / a: I need the bathroom. / b: You can go in the future!
[living room, day] b: It's tomorrow! It works! (lights_on) / a: I should have been at work an hour ago.
b: Then we go back! / a: How long does that take?
b: Just as long. Bring a pillow.
belief: is somebody's child
[living room, day] b: It's so young! Where are its parents? / a: At the store.
b: It ate all its dinner! / a: That was {my dinner|something of a's that such a thing could take in}.
b: Look how big it is! It's only Wednesday! (grow) / a: Stop feeding it.
b: You have to teach it something too! / a: I taught it {to be quiet|what this thing does all day anyway, 'to ...'}.
b: It's better at it than you! / a: I'm very proud. Don't tell it.
[hallway, evening] b: There's somebody at the door! (open) / a: Somebody very big. / b: It has her eyes!
a: Say it ate vegetables.
belief: makes the weather
[garden, day] b: I asked it for sun, and look! / a: It's July.
b: Rain, please! (rain) / a: Say thank you, and stop it.
a: Now snow. But only on one house. / b: Which one? / a: {The loud one|which neighbor deserves the snow: what annoys a about them, 'the one ...'}.
[garden, night] b: It's snowing on us! (snow) / a: Fair.
[street, day] b: Everybody wants something now! I have a list! / a: What do they want? / b: To know who ordered the Mondays!
[living room, evening] b: Somebody ordered fifty-two of them! / a drinks her tea
a: Fine. The Mondays were me.
possibility: could say something any day
[living room, day] b: It nearly spoke! / a: What did it nearly say? / b: Something with M!
b: I told my boss that I can't come. / a: For how long? / b: Until it speaks.
a: I'll sit down for a minute. / b: Everybody says that at first.
[living room, night] b: Week three. / a: Don't breathe so loud. It's thinking.
b: Now! Now! (shake) / they hold each other's hands
b: It spoke! Did you hear it? / a: One word. / b: It was beautiful! What was it?
a: Move.
possibility: is kept for a special day
[living room, day] b: Can we use it today? / a: No. That's for a special day.
b: It's my birthday! / a: That happens every year.
b: {My sister is getting married|a nice event that b is happy about, a short sentence}! / a: That's not special. That's Saturday.
[living room, evening] b: We're old now. / a: We're not that old. / b: You have {a stick|what an old person has, or something of an old person}.
b: Today is the day! I feel it! (confetti) / a: Fine. Slowly.
b: It's perfect! It has never been touched! / a: There's a label on it.
a: Best before nineteen ninety-four.
possibility: is in a competition
[living room, day] b: I entered it in a competition! / a: What can it do? / b: {Nothing|what this thing does all day, one to three words}! For hours!
b: Today we train! Don't talk to it! / a: I never talk to it.
b: The neighbors have one! It hasn't moved since March! / a: That's not talent. That's {glue|the honest reason why this thing doesn't move}.
[street, day] b: It's shaking! It's nervous! (shake) / a: So is mine. My leg, I mean.
b: They're reading out the names! / a: Breathe.
b: Second place! Second place! (confetti) / a: How many took part?
b: One.
possibility: may be worth a fortune
[living room, day] b: One like this was sold for a million! / a sits up for the first time today / a: Give me the phone.
a: Hello, boss. I never liked you. / b: Tell him about {his hair|something about the boss that everybody sees and nobody says}!
b: I wrapped it in the old blanket! / a: Carry it like a baby. / b: We don't have a baby. / a: We have a million.
[office, day] b: He's been looking at it for an hour. / a: That's a good sign.
b: He says four! / a: Four million? / b: Just four.
[living room, evening] a: Hello, boss. About earlier. / b: We did sell something, though!
b: He paid nine thousand for the blanket.
possibility: might leave them one day
[living room, day] b: It's closer to the door every day! / a: Two centimeters. I measured.
b: I tell it something nice every hour! / a: {It looks tired|how such a thing looks after b has talked to it, a short sentence}.
b: Now you say something nice! / a: It's not the worst thing here. (shake)
[hallway, night] b: If we sleep here, it can't get out! / a: Your foot is in my face.
[hallway, day] b: The door is open! I can't look! (open) / a: You can look. It's still here.
b: It stayed! It loves us! / a: Then why is there an echo?
a: Everything else left.
possibility: could win the lottery for them
[living room, day] b: It gave me the lottery numbers! / a: How? / b: It fell on them!
b: I'll buy {a boat|something big and useless that b would buy for this thing}! What will you do? / a: Never be polite again.
[street, day] a: {Your baby is ugly|something rude and true to say to a neighbor}. / b: We haven't won yet! / a: I couldn't wait.
[living room, night] b: Seven! We have seven! / a: Everybody has seven. (shake)
b: All six! All six are right! (confetti) / a: Give me the ticket.
b: You have the ticket. / a: You have the ticket.
b: I thought you bought it.
unseen: moves a little every night
[living room, day] b: It stood somewhere else yesterday! / a: I'll draw a line. (shake)
[living room, night] b: Three centimeters over the line! / a: Where does it want to go?
b: Maybe {to the sea|where this thing would go on holiday, 'to ...'}! / a: Nobody asked if I want to come.
b: We stay awake until it moves! / a: You blinked. / b: I didn't!
the light goes out for one second (lights_off) / b: Who did that?
it is further away and looks as if nothing had happened (lights_on) / b: It's so fast! Where is it going? / a: It's not going to anything.
a: It's moving away from you.
unseen: has a visitor every night
[kitchen, day] b: There were two cups on the table! / a: I drink from the bottle. / b: So it had a visitor!
b: I heard them last night. / a: What did they talk about? / b: {The price of electricity|what two such things would talk about at night}!
a: Nobody introduced me. / b: You were asleep! / a: I'm always asleep. They know that.
[kitchen, dark] b: Now we hide and wait! (lights_off) / a: You're sitting on me.
b: There! There are two of them! (lights_on) / b: Hello! / a: Now they're not talking.
b: Did they say anything to you? / a: Yes. They were polite.
a: They asked if we could be quieter.
unseen: keeps a diary
[bedroom, day] b: I found its diary! / a: We don't read other people's diaries. (look)
a: Page one. / b: You said we don't! / a: I'm checking if it's a diary.
b: There are eleven pages about me! / a: Any good? / b: There's {a drawing|what such a thing would put into a diary beside the words}!
a: And about me? / b: One word. / a: I don't want to know it.
a: What's the word? / b: Still. / a: Still what? / b: Just still.
b: I think that's nice! / a: There's a page for today.
a: Today: they are reading this.
unseen: follows b
[kitchen, day] b: It's behind me again! / a: It always stands there.
[living room, day] b: See? Now it's here! (roll_in) / a: That is a bit much.
[garden, day] b: Quick, hide with me! / a: Behind what? / b: Behind that. Oh no. (roll_in)
b: Maybe it likes {my smell|what exactly this thing could like about b}! / a: Let's not guess.
b: What do you want from me? (shake) / a: Quiet. It's answering.
a listens for a long time and nods / b: What did it say?
a: It wants you to stop following it.
unseen: belonged to somebody else before
[living room, day] b: There's a name on the bottom! Greg! / a: Who's Greg?
b: It has been so {quiet|how this thing behaves when it is sad, one adjective} lately. / a: So it misses Greg. / b: Are you jealous?
a: No. What does Greg have? / b: A name on it.
b: We have to bring it back to him! / a: I'll get my coat. / b: You already have your coat on.
[hallway, evening] b: Hello, Greg! Look who's here! (open) / a: He's very pale.
b: He closed the door! / a: He pushed a note through. / b: What does it say?
a: He has moved twice because of it.
small_win: is the boss now
[living room, day] b: It's the boss now! / a: Since when? / b: Since the meeting you slept through.
b: Nobody sits down before ten! / a: It is nine.
b: I got a title! I'm {the Vice Everything|a long, proud job title that fits this thing}! / a: What do you do? / b: Everything.
b: You got a written warning! / a: For what? / b: You {sighed|what a did wrong in the eyes of this thing, one verb in the past}.
a: That's ridiculous. / b: That's two. (drop)
[office, evening] a: I'd like Friday off, please. / b: It's thinking. (shake) / a: Friday is all I ask.
b: It says you don't work here.
small_win: is running for mayor
[living room, day] b: It's running for mayor! / a: What does it promise? / b: {Nothing|what this thing would promise the voters, one to three words}!
a: Finally an honest one. / b: I'm in charge of hugging the voters!
[street, day] b: The other one has been talking for two hours! / a: And ours? / b: Not one word. They love it!
b: I hugged all the voters! Some of them twice! / a: That one is a mailbox.
[living room, night] b: It won! It got every vote! (confetti) / a: Every vote? / b: Every vote but one.
b: Who would do that? / a drinks her tea (look)
a: It hasn't stopped looking at me since.
small_win: has more friends than they do
[living room, day] b: It's giving a party! / a: Here? / b: Forty guests!
a: Are we invited? / b: I'm looking! I'm not on page one!
a: We're on page two. / b: We're invited! / a: Page two has a title.
[garden, night] b: Look, they're all here! (multiply) / a: That's {my glass|something of a's that a guest of this thing would use}.
b: It looks so much fun in there! / a: It's our kitchen. We've been in there.
b: Somebody is waving at us! / a: They want {more ice|what a guest at the party of such a thing asks for}. / b: Why us?
a: Page two is the staff.
small_win: is famous
[street, day] b: Somebody wanted an autograph! / a: Yours? / b: No! Its!
a: What did it do? / b: It {stood there|what this thing does, in the past, two words}! / a: I do that too.
b: It said nothing for an hour, on television! / a: And? / b: They called it {brave|one word of praise from a critic}!
[living room, evening] b: It wrote a book! Three hundred pages! / a: Are we in it?
b: Page two hundred and twelve! / a: Give it to me.
b: How long is our part? / a: One sentence. / b: Read it! Read it!
a: "I live alone."
small_win: won a prize
[living room, day] b: It won a prize! / a: What for? / b: For {its whole life|what exactly this thing can get a prize for}!
a: I've done that for years. / b: Did anybody call? / a: No.
[office, evening] b: Bravo! Bravo! / a: Nothing has happened yet. (confetti)
b: It's thanking its parents! / a: Now the neighbors. / b: Now {the weather|something that this thing would really thank for its success}!
b: Now it's us! It's looking at us! / a: Sit up straight.
b: I was crying too loud! What did it say? (look)
a: "And the other two."
small_win: has a's job now
[living room, day] b: It has your job now! / a: Since when? / b: Since they compared you two.
a: What does it have that I don't? / b: It came early. And it didn't sigh.
b: The boss says it's {a wonderful listener|a quality of this thing that a boss would praise, 'a ...'}! / a: He never asked me to listen.
[office, day] a: That's a bigger desk than mine. (grow) / b: It's your desk. It just looks bigger now.
a: Is there anything left for me? / b: It's thinking about it.
[living room, evening] b: You got a job! What is it? / a: Its old one. / b: What do you do?
a: I stand where it stood.
small_win: got rich overnight
[living room, day] b: It's rich now! / a: How rich? / b: I'll whisper it. / a stands up straight
a: Are you comfortable? Would you like {some tea|what one would politely offer to exactly this thing}? / b: You've never asked me that!
b: There are friends at the door! (open) / a: They've known it since this morning.
[street, evening] b: What a big house! / a: We've been waiting for two hours.
b: The butler asks who we are! / a: Tell him {we lived together|what a and b were for this thing, a short sentence with 'we'}. / b: He says everybody says that.
[living room, night] b: A letter! It left us something! (drop) / a: How much is it? / b: It's a long number!
a: It's the bill for the party.
"""


def _situations(text):
    """{engine: [(what the thing does, [lines and marks, the last line too])]}"""
    out = {}
    for block in re.split(r"\n(?=\w{3,}: )", text.strip()):
        head, *steps = block.splitlines()
        engine, what = head.split(": ", 1)
        rows = [x.strip() for step in steps for x in re.split(r" / |(?<=\])|(?=\([a-z_]+\))|(?<=\))", step)]
        out.setdefault(engine, []).append((what, [x if x[0] in "[(" or x[1:3] == ": " else f"(look: {x})" for x in rows if x]))
    return out


SITUATIONS = _situations(SITUATIONS)
BLANK = re.compile(r"\{([^|{}]*)\|([^{}]*)\}")

FILL = """You are a comedy writer. You get a tiny sketch about a thing in a home, with numbered blanks. In each blank stands what was there when the \
sketch was about something else, and what may stand there. Fill every blank anew, so that the sketch only works with this one thing: a {thing}.
First "facts": six small true facts about a {thing} at home: what it does all day, its parts, its noise, what people do to it and with it, what it \
gets blamed for, what it sees and hears.
Then three different fillings for each blank. A filling has 1 to 5 words and stands in the sentence exactly in the place of the old one: with the \
words around it, it must be correct, natural English. It is plain and concrete, and funny because it is so exact.
Reply with JSON only: {{"facts": ["..."], "blanks": {{"1": ["...", "...", "..."], "2": ["...", "...", "..."]}}}}"""

CHOOSE = """You check the lines of a comedy sketch. For each number you get the line before it, some versions of the line, and the line after it. Throw out \
what isn't correct English, what makes no sense at once, and what doesn't answer the line before. Of the others take the one that is the funniest because \
it could only be said about this one thing. Reply with JSON only, the letter of the best version for each number: {"1": "A"}"""

FIT = """A viewer has an idea for a tiny comedy sketch about a and b, two people who share a home. You get a list of finished sketches about "it". First \
decide what "it" is in the viewer's idea: the one thing, animal or place that the idea is about. Then choose the three sketches whose last line would be \
the funniest surprise when they are told again about this idea. Reply with JSON only: {"it": "one or two plain words, never a person", "about": "the idea in one \
plain sentence: what a and b have to do with it, and what goes wrong", "alive": true when it behaves like a person in the idea, else false, "choose": \
[three numbers, the best one first]}"""

RETELL = """You are a comedy writer. A viewer has an idea for a tiny sketch about two people who share a home:
{who}
You get a sketch that works, about something else, in numbered rows. Tell the same joke about the viewer's idea: a new row for every old one. Each new \
line has the same speaker and does the same job as the old one: the news stays news, the question a question, the demand a demand, the surprise a \
surprise. But what they talk about is the idea now, and nothing else. At most four lines may stay as they are, those that fit the idea perfectly.
First "world": eight small exact things that really belong to this idea, all true and ordinary: who one meets there, what one needs, what is written \
there, what it costs, what always goes wrong. Nothing invented and nothing magical that isn't in the idea.
Then "rows", with things of this world in them. A line has 3 to 8 words of natural spoken English and answers the line before it. The first line says \
what the idea is. a and b are on the same side, nobody else speaks. Nobody explains, nobody finds anything odd. The last line is the surprise: short, \
dry, a fact that was true all along; it keeps the point of the old one. A row in [ ] is the place and the light, choose what fits: {places}; {lights}.
Reply with JSON only: {{"world": ["..."], "rows": {{"1": "[place, light]", "2": "b: ..."}}}}"""

FACES = """You direct a tiny comedy sketch. You get its lines with numbers. Reply with JSON only:
{{"title": "2 to 5 plain words that make curious and don't give the end away",
"song": one of {songs},
"size": how big the main thing really is, one of {sizes},
"faces": {{"1": "mood act", ...}}: the face of who speaks, for every line. Moods: {moods}. Acts, mostly talk: {acts}. a says the oddest things flat, \
without any expression, and is huffy, soft or shocked only at two or three lines. b shows everything, and changes the face with every line,
"props": {{"3": "thing"}}: for at most three lines another thing that the line names and that can stand in the room, one word of that line}}"""


class NoStory(RuntimeError):
    """The AI couldn't be asked, or nothing of what it wrote can be used. Its text is for the user."""


def _ask(ask, *question, **more):
    """ask = a function of llm or story_editor that takes address and model first."""
    import settings
    o = settings.load_settings()["ollama"]
    for left in reversed(range(TRIES)):
        try:
            return ask(o["url"], o["model"], *question, **more)
        except (OSError, ValueError) as exc:                # no answer, or no JSON
            if not left:
                raise NoStory(f"The AI didn't answer ({exc.__class__.__name__}). Is Ollama running?") from exc


def _get(answer, key, kind):
    """A part of an answer when it has the type it should have, else an empty one."""
    value = answer.get(key) if isinstance(answer, dict) else None
    if kind is dict and isinstance(value, list):            # a list instead of {"1": ...}
        value = {str(n): x for n, x in enumerate(value, 1)}
    return value if isinstance(value, kind) else kind()


def _words(text):
    return re.findall(r"[a-z0-9]+", str(text).lower())


# ---- a sketch = rows: ("place", "kitchen", "night") | ("see", "shake"), "none" = they only look | ("a" or "b", line)
_ROW = re.compile(r"^[\W\d]*?(?:(?P<who>[ab])\b[^:\w]*:\s*(?P<say>.+)|\[(?P<place>[^\]]+)\].*|\((?P<see>[^)]+)\).*)$", re.I)


def _known(text, table, default=None):
    """The word of the table that comes first in the text."""
    words = f"_{'_'.join(re.findall(r'[a-z]+', str(text).lower()))}_"
    found = [(words.index(f"_{w}_"), -len(w), w) for w in table if f"_{w}_" in words]
    return min(found)[2] if found else default


def parse(text):
    """What a model wrote -> rows; everything else it says is left out."""
    rows = []
    for m in filter(None, map(_ROW.match, str(text).splitlines())):
        if m["who"]:
            if say := S.clean(m["say"].replace("*", "")):
                rows.append((m["who"].lower(), say))
        elif m["place"]:
            rows.append(("place", _known(m["place"], S.PLACES), _known(m["place"], S.LIGHTS, "day")))
        elif event := "none" if m["see"].lower().startswith("look") else _known(m["see"], S.EVENTS):
            rows.append(("see", event))
    while rows and rows[-1][0] in ("place", "see"):         # nothing comes after the last line
        rows.pop()
    return rows


def talk(rows):
    """The rows as text."""
    return "\n".join(f"[{(r[1] or 'living_room').replace('_', ' ')}, {r[2]}]" if r[0] == "place" else f"({r[1]})".replace("none", "look") if r[0] == "see" else f"{r[0]}: {r[1]}" for r in rows)


def said(rows):
    return [r for r in rows if r[0] in ("a", "b")]


SMALL = set("the and are was were our your his her its for but too not can has have had with that this they them she him you from get gets".split())


def _names(idea, lines):
    """Do the lines name what the idea is about?"""
    return bool({w[:4] for w in _words(idea) if len(w) > 2 and w not in SMALL} & {w[:4] for x in lines for w in _words(x)})


def problem(rows, old, idea):
    """Why a sketch about the user's idea is no good, "" when it is. old: the rows of the one that was told again; idea: the words it is about."""
    lines = [r[1] for r in said(rows)]
    flat = [" ".join(_words(x)) for x in lines]
    if not S.LINES[0] <= len(lines) <= S.LINES[1]:
        return f"{len(lines)} lines"
    if sum(not S._short(x) for x in lines) > 1 or not S._short(lines[-1]):
        return "lines too long"
    if len(set(flat)) < len(flat) - 2:
        return "the same lines again and again"
    if any(map(S._bad, lines)):
        return "a line that can't be said"
    before = [" ".join(_words(r[1])) for r in said(old)]
    if sum(x not in before for x in flat) < 4:
        return "still the old sketch"
    if not _names(idea, lines):
        return "nothing about the idea"
    return ""


# ---- no idea: a situation, a thing, and words that only fit this thing
def _new(items, past, text=str):
    """The items in any order, without what the last skits were about."""
    fresh = [x for x in items if f" {' '.join(_words(text(x)))} " not in past] or items
    return random.sample(fresh, len(fresh))


def _situation_of(avoid, find):
    """[(engine, thing, premise, rows as text)]: one for each of the engines used least lately, each with a thing of its own."""
    stories = [x if isinstance(x, dict) else {"title": x} for x in avoid or []]
    engines = [s.get("engine") for s in stories]
    past = " | ".join(["", *(" ".join(_words(s.get(k) or "")) for s in stories for k in ("title", "premise")), ""])
    things = (t for t in _new(THINGS, past) if find(t, ""))
    out = []
    for engine in sorted(_new(list(SITUATIONS), ""), key=engines.count)[:ENGINES]:
        what, rows = _new(SITUATIONS[engine], past, lambda x: x[0])[0]
        if thing := next(things, None):
            out.append((engine, thing, f"The {thing} {what}.", rows))
    return out


def _put(row, new):
    """The line with a new filling, or "" when it can't stand there. The model may also send the whole line."""
    m = BLANK.search(row)
    before, after = row[:m.start()], row[m.end():]
    new = S.clean(re.sub(r"^[ab]: ", "", new) if isinstance(new, str) else "")
    if new.lower().startswith(before[3:].lower()) and before[3:]:
        new = new[len(before) - 3:]
    if (rest := after.strip()) and len(rest) > 1 and new.lower().endswith(rest.lower()):
        new = new[:-len(rest)]
    new = new.strip(" .,!?;:\"'")
    starts = re.findall(r"(?<!\w)'([\w']+ )", m[2].lower())            # 'to ...' in the blank: it has to begin like that
    if starts and not new.lower().startswith(tuple(starts)):
        return ""
    if not new or len(new.split()) > 6 or before.split()[-1].lower() == new.split()[0].lower():
        return ""
    if before[3:] and before.rstrip()[-1] not in ".!?":
        new = new if new.split()[0] in ("I", "I'm", "I'll", "I've") or not new.split()[0].istitle() or m[1][0].isupper() else new[0].lower() + new[1:]
    else:
        new = new[0].upper() + new[1:]
    line = before + new + after
    return line if S._short(line[3:]) == line[3:] and not S._bad(line) else ""


def _filled(situation, log):
    """The rows of the situation with the blanks filled for its thing. Without an answer the blanks stay as they stand."""
    engine, thing, premise, rows = situation
    plain = [BLANK.sub(lambda m: m[1], x) for x in rows]
    at = [i for i, x in enumerate(rows) if BLANK.search(x)]
    if at:
        def numbered(i):
            return BLANK.sub(lambda m: f"[{at.index(i) + 1}: {m[1]}]", rows[i]) + "".join(f"     (blank {at.index(i) + 1} = {m[2]})" for m in BLANK.finditer(rows[i]))
        sketch = "\n".join(numbered(i) for i, x in enumerate(rows) if x[:3] in ("a: ", "b: "))
        r = _ask(llm.chat_json, FILL.format(thing=thing), f"The sketch: {premise}\n{sketch}", .8, max_tokens=700)
        choice, asked = {}, []
        spoken = [i for i, x in enumerate(rows) if x[:3] in ("a: ", "b: ")]
        for n, i in enumerate(at, 1):
            new = _get(_get(r, "blanks", dict), str(n), list)
            choice[n] = list(dict.fromkeys(filter(None, (_put(rows[i], x) for x in new[:3]))))
            if len(choice[n]) < 2:                          # else the old words win too often, and every thing gets the same skit
                choice[n].append(plain[i])
            random.shuffle(choice[n])
            k = spoken.index(i)
            asked.append("\n".join([f"{n}.", f"before: {plain[spoken[k - 1]] if k else '-'}", *(f"{letter}) {x}" for letter, x in zip("ABCD", choice[n])),
                                    f"after: {plain[spoken[k + 1]] if k + 1 < len(spoken) else '-'}"]))
        best = _ask(llm.chat_json, CHOOSE, f"The sketch: {premise}\n\n" + "\n\n".join(asked), .1, max_tokens=150)
        for n, i in enumerate(at, 1):
            letter = "ABCD".find(str(best.get(str(n)))[:1].upper() or "-")
            if 0 <= letter < len(choice[n]):
                plain[i] = choice[n][letter]
    log(f"  [skit] {premise} " + " | ".join(plain[i] for i in at))
    return parse("\n".join(plain))


# ---- the user's idea: a sketch that works, told again
def _retold(idea, people, find, log):
    """([(engine, thing, premise, rows)], is the thing alive)"""
    offer = [(engine, what, parse("\n".join(BLANK.sub(lambda m: m[1], x) for x in rows))) for engine, items in SITUATIONS.items() for what, rows in items]
    random.shuffle(offer)
    r = _ask(llm.chat_json, FIT, "The sketches:\n" + "\n".join(f"{i}. it {what} ... {rows[-1][1]}" for i, (_, what, rows) in enumerate(offer, 1)) + f"\n\nThe idea: {idea}",
             .2, max_tokens=300)
    it = S._thing({"name": r.get("it")})["name"]
    chosen = [int(n) for n in dict.fromkeys(map(str, _get(r, "choose", list))) if n.isdigit() and 0 < int(n) <= len(offer)][:ENGINES] or [1, 2, 3]
    rule = RETELL.format(who="\n".join(f"{k}: {p}" for k, p in zip("ab", people)), places=", ".join(p.replace("_", " ") for p in S.PLACES), lights=", ".join(S.LIGHTS))
    out = []
    for n in chosen:
        engine, what, old = offer[n - 1]
        told = [x for x in old if x[0] != "see"]            # what happens stays what it is
        question = f"The old sketch: it {what}\n" + "\n".join(f"{i}. {talk([x])}" for i, x in enumerate(told, 1)) + \
            f"\n\nThe viewer's idea: {idea}\nIn other words: {S.clean(r.get('about'))}\n" + (f"it = the {it}" if it else "")
        for _ in range(DRAFTS):
            new = _get(_ask(llm.chat_json, rule, question, .8, max_tokens=900), "rows", dict)
            rows = _aligned(old, new)
            why = problem(rows, old, f"{idea} {it}")
            log(f"  [skit] like 'it {what}' " + (f"- out: {why}" if why else f"... {rows[-1][1]}"))
            if not why:
                out.append((engine, it if it and find(it, "") else "", idea, rows))
    clear = [x for x in out if _names(f"{idea} {it}", [r[1] for r in said(x[3])[:4]])]          # a viewer knows at once what it is about
    return clear or out, r.get("alive") is not False


def _aligned(old, new):
    """The old rows with the new lines and places in them; a line that is missing is an empty one, and `problem` counts it."""
    out, n = [], 0
    for row in old:
        if row[0] == "see":
            out.append(row)
            continue
        n += 1
        text = str(new.get(str(n)) or "")
        if row[0] == "place":
            out.append(("place", _known(text, S.PLACES, row[1]), _known(text, S.LIGHTS, row[2])))
        else:                                               # the model's own a or b counts: it may have moved a line
            out += [x for x in parse(text if re.match(r"\W*[ab]\s*:", text) else f"{row[0]}: {text}") if x[0] in "ab"][:1]
    return out


def _follows(sketches, best, log):
    """(the first sketch, the best one before the others, that a cold reader can follow, why it is weak or "")"""
    seen = []
    for x in [sketches[best], *(s for i, s in enumerate(sketches) if i != best)][:READ]:
        v = _ask(story_editor.read, x[2], [f"{who}: {say}" for who, say in said(x[3])])
        if not v or v["share"] <= BROKEN:
            return x, ""
        log(f"  [skit] '... {x[3][-1][1]}' doesn't follow: " + story_editor.notes(v).replace("\n", "; "))
        seen.append((v["share"], len(seen), x, "Some lines don't follow: " + "; ".join(why or f"line {n}" for n, why in v["broken"][:3])))
    return min(seen)[2:]


# ---- the pictures
SEATS = {("bedroom", "night"): "bed", ("living_room", "evening"): "sit", ("living_room", "night"): "sit", "office": "counter", "kitchen": "counter"}
AT = {"hand": "table", "small": "table", "normal": "between", "big": "beside", "giant": "behind"}
FACE_ACTS = [x for x in S.ACTS if x not in ("hold", "walk_in", "walk_off")]        # these need more than a face
ROOM = {"door", "window", "floor", "wall", "table", "bed", "couch", "house", "street", "light", "sun"}      # the places have their own
COMES, GOES = ("appear", "pop_up", "roll_in", "drop"), ("vanish", "fly_off")


def pictures(rows, thing, alive, size, faces, props, find):
    """The rows as raw scenes for `mend`. A line and its answer are one picture, or two faces when the one before showed both; what happens
    comes with the line after it. faces {number of the line: "mood act"}, props {number of the line: another thing}."""
    events = [r[1] for r in rows if r[0] == "see"]
    there = next((e not in COMES or e == "drop" for e in events if e in COMES + GOES), True)       # what appears later isn't there yet
    count, last, calm = 0, len(said(rows)), 3
    scenes, scene, silent, place, light = [], None, False, "living_room", "day"
    for row in rows:
        if row[0] == "place":
            place, light, scene = row[1] or place, row[2], None
            continue
        full = scene and scene["lines"] and (len(scene["lines"]) > 1 or scene["lines"][0]["who"] == row[0] or count == last - 1)      # the last line is alone
        if row[0] == "see" or not scene or full or silent:
            pose = SEATS.get((place, light)) or SEATS.get(place, "stand")
            scene = {"place": place, "light": light, "event": "none", "beyond": "street", "things": [], "lines": [],
                     "a": {"pose": pose, "mood": "flat"}, "b": {"pose": pose, "mood": "soft"}}
            scenes.append(scene)
        if row[0] == "see":
            scene["event"] = row[1]
            there = there or row[1] in COMES
        else:
            who, say = row
            count += 1
            face = str(faces.get(str(count)))
            scene["lines"].append({"who": who, "say": say})
            mood = _known(face, S.MOODS, "flat" if who == "a" else "happy" if say.endswith("!") else "soft")
            if who == "a" and mood != "flat":               # a calm face is funny as long as it nearly always is
                calm -= 1
                mood = mood if calm >= 0 and mood in ("soft", "huffy", "shocked", "pleading", "scared") else "flat"
            scene[who].update(mood=mood, act="talk" if mood == "flat" else _known(face, FACE_ACTS, "talk"))       # who is flat stands still, that's the joke
        if thing and there and not scene["things"]:
            scene["things"].append({"name": thing, "size": size, "alive": alive, "at": AT[size]})
        prop = S._thing({"name": props.get(str(count))})["name"] if row[0] != "see" else ""
        if prop and prop not in ROOM and len(scene["things"]) < 2 and prop != thing and set(_words(prop)) <= set(_words(row[1])) and find(prop, ""):
            scene["things"].append({"name": prop, "size": "small", "at": "floor"})
        silent = row == ("see", "none")
        if row[0] == "see" and row[1] in GOES:
            there = False
    out, room = [], S.SCENES[1] - 1 - max(0, S.QUIET - sum(not s["lines"] for s in scenes))         # `mend` needs some for itself
    for i, s in enumerate(scenes):
        speak = [x["who"] for x in s["lines"]]
        s["view"] = f"close_{speak[0]}" if len(speak) == 1 and s["event"] == "none" else "both"
        if len(speak) > 1 and s["event"] == "none" and out and out[-1]["view"] == "both" and len(out) + len(scenes) - i < room:
            out += [{**s, "lines": [line], "view": f"close_{line['who']}"} for line in s["lines"]]
        else:
            out.append(s)
    return out


# ---- the whole way
def write(idea, people, avoid, find, log=print):
    """A story (see skit_story), mended, without characters and seed, plus "engine" and "premise": keep them, a later `avoid` reads them.
    people: [{"name", "about"}] of a and b; avoid: the last stories, the newest last (or just their titles); find: skit_things.find.
    NoStory with a sentence for the user when the AI can't be asked or writes nothing that can be used."""
    idea, alive = S.clean(idea)[:300], True
    if idea:
        about = [f"{p.get('name')}, {S.clean(p.get('about')) or 'an ordinary grown-up'}" for p in people]
        sketches, alive = _retold(idea, about, find, log)
    else:
        sketches = [(*x[:3], _filled(x, log)) for x in _situation_of(avoid, find)]
    if not sketches:
        raise NoStory("The AI wrote nothing that makes a skit. Try again, or say your idea in other words.")
    best = _ask(story_editor.best_of, [(x[2], talk(x[3])) for x in sketches], log=log, ties=True)
    (engine, thing, premise, rows), why = _follows(sketches, best, log) if idea else (sketches[best], "")       # the hand-built ones follow

    ask = FACES.format(songs=", ".join(S.SONGS), sizes=", ".join(f"{k} ({v} m)" for k, v in S.SIZES.items()), moods=", ".join(S.MOODS), acts=", ".join(FACE_ACTS))
    r = _ask(llm.chat_json, ask, f"The sketch: {premise}\nThe main thing: {thing or 'none'}\n" + "\n".join(f"{n}. {who}: {say}" for n, (who, say) in enumerate(said(rows), 1)),
             .6, max_tokens=600)
    size = _known(r.get("size"), S.SIZES, "small")
    scenes = pictures(rows, thing, alive, size, _get(r, "faces", dict), _get(r, "props", dict), find)
    story, notes = S.mend({"title": r.get("title") or premise, "song": r.get("song"), "idea": idea, "weak": bool(why), "why": why, "scenes": scenes}, [], find)
    for note in notes:
        log(f"  [skit] {note}")
    for key, p in zip("ab", people):
        for line in (x for s in story["scenes"] for x in s["lines"] if p.get("name")):
            line["say"] = re.sub(rf"\b{re.escape(p['name'])}\b", "{%s}" % key, line["say"], flags=re.I)
    del story["characters"], story["seed"]
    return {**story, "engine": engine, "premise": premise}
