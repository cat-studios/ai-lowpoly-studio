"""
Skits: the writer. An idea (or none) -> a story for `skit_story.mend`. Whatever writes everything else (llm.py) writes this too.

What a small model can and can't do was tried out (gemma3:12b, 2026-12-30). Asked for ideas it writes the same six, asked for a plan it writes an
essay, its own endings stop anywhere, and as a judge it can't tell a good one from a bad one. It is good at small exact details, and at telling
a joke that works again about something else. So the jokes are built by hand, SITUATIONS below, and the AI plays them:

    no idea         code takes situations that weren't told lately, and a thing when it is about one; the AI finds words that only fit this one for
                    the {blanks}
    the user's idea the AI cuts it into scenes. When it is one situation, code offers jokes of its kind, the AI chooses those whose last line fits and tells them
                    again, a new line for every old one; code throws out what breaks a rule, and what a reader who doesn't know the idea takes for another story
    its own story   an idea that says what happens first and what later, or that no joke fits: code makes a frame of its scenes (who is there, who speaks,
                    what each line is for), the AI plans what goes further in it, writes the lines, and then only last lines, to choose from
    then            the sketches play against each other. A cold reader (only for the user's idea) names what doesn't follow in the best one; then
                    the next one is read. None that follows = "weak" and "why"
    pictures        by code, from the sketch: scenes, views, light, poses, things. The AI adds a face for each line, title, song and size
"""
import random
import re

import llm
import propwords as PW
import skit_story as S
import story_editor
from persona import names_kin

ENGINES, DRAFTS = 3, 2                  # joke engines a run; for the user's idea: tries of each situation
OWN = 3                                 # drafts of an idea's own story
KEPT = .5                               # of a sketch told again, so much may be old lines. The model is asked for four at most; with four as the limit no good joke was left
AGAIN = 30                              # the same situation comes back after so many skits at the earliest
OFFER = 25, 10                          # situations that the model may choose from for an idea: of the kind that fits, of the other one
READ = 3                                # so many of them are read at most, to find one that follows
BROKEN = .4                             # weak = more of the lines than this don't follow. The reader of story_editor is strict with jokes: a good skit had .29, bad ones .46 and .69
TRIES = 3                               # of one question: the graphics card is shared, and an answer may be no JSON

THINGS = """alarm clock, armchair, backpack, balloon, bathtub, blanket, book, bucket, cactus, cake, calendar, camera, candle, carpet, chair, cheese, cushion,
duck, egg, fridge, garden gnome, guitar, hairdryer, kettle, key, lamp, mailbox, microwave, mirror, mug, phone, piano, pigeon, piggy bank, pillow, pizza,
plunger, printer, pumpkin, radio, robot, rubber duck, scarecrow, shoe, snowman, sofa, stapler, suitcase, teapot, teddy bear, television, toaster, toilet,
traffic cone, trash can, trophy, vacuum cleaner, watering can""".replace("\n", " ").split(", ")

# A block: engine, who it is about: what they do; then the steps, and the last line, a fact that was true all along. Who: nobody named = any of THINGS,
# "they" = a and b, or the things it works with. {x; y} in the first line: one of these; $ = the one that was taken, or the thing.
# A step: [place, light], lines of a (the calm one) and b (the happy one), {a blank as it stands | what may stand there instead},
# {...|+...} = what the line names there is in the room and has to be seen, when there is a model of it,
# (event of S.EVENTS), which comes with the next line; (drop: big piano) = with this thing, (open: office) = with this place behind the door,
# (with: suitcase) = it is there from now on, until the place changes. An event comes after the first line that follows it when the other one answers,
# else before it; what arrives, the door and the light always come before. The same [place, light] once more = a new picture.
# Without a or b in front: what somebody does, a picture without words. (hug) after the last line: a touch of S.TOUCHES that answers it, (pat: a) = a does it.
# To add a situation, add a block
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
[kitchen, day] b: I'm doing its job now! / a: Is it hard? / b: I have to stand very still!
b: It's watching me! It has remarks! / a: So do I.
[living room, evening] b: It's so relaxed now! / a: It looks the same as before. / b: Not inside!
a: Then I'm retiring too. / b: You can't! / a: Why not? (look)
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
b: It never {complained|what this thing never did wrong, one verb in the past}. Not once in nine years! / a: That's in its file.
a: It's not about you. It's about money. (shake) / b: We have no money?
b: It never had many things. / a: One very small box.
b: My reference says that it {hums at night|a small bad habit of this thing, a verb with -s first}. / a: Honest. Good.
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
[hallway, night] (appear) b: It's here! It was only outside for air! / a: Then we can throw the letter away. / b: No, I'll keep it. Wait.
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
(appear: book) b: Look, here are all the old marks! / a: Nobody ever got a ten.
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
a: With whom? / b: The one {across the street|where another one of its kind lives}! Just like it!
b: I help it with the letters! / a: That's why they {smell of soap|what a letter from this thing has that no other letter has}. (fly_off)
[hallway, night] b: It should have been home at ten. / a: I'm not waiting. I like this chair.
(roll_in) b: It's back! How was it? / a: It's smiling. Leave it alone.
[living room, day] a: It's nice that it has somebody. / b: There's a truck at the door! / a: She's moving in?
b: With her nine children.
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
[living room, evening] a: It earns more than I do. / b: It's also hiring! It needs a cleaner!
b: It asked about you.
offers: was sold to the neighbours
[living room, day] b: Where is it? / a: I sold it. Next door. / b: For how much?
a: Twelve. / b: Only twelve? It can hear you!
[living room, evening] they both look at the empty place / a: I'm not looking at it. / b: You're looking at it.
b: I hear it through the wall. It {sings|the noise this thing makes when it's fine, one verb with -s}! / a: It never did that here.
[street, night] a: I'd like it back. / b: They want four hundred!
[living room, night] (appear) b: It's home! / b: Where did you get four hundred?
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
[living room, day] b: They took it! They want five hundred! / a: Offer them four. / b: Four hundred? / a: Four.
b: They sent a photo! It's at the {beach|where exactly this thing would love to be}! / a: It never looked like that here.
b: Another one! It's wearing sunglasses! / a: Is that a pool?
[living room, evening] b: They don't want money any more! They like it! / a: What does it get for dinner? / b: Three courses! (look)
b: We have to save it! / a: Write to them. / b: What should I write?
a: Ask if they have a double room.
offers: wants to buy b
[living room, day] b: It made an offer for me! / a: How much?
b: Three hundred! / a: That's an insult. / b: Thank you!
a: I want six. / b: You're selling me? / a: I'm listening.
b: Tell it what I'm good at! (shake) / a: She can {open jars|something easy that this thing can't do itself, a verb first}.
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
(lights_on) b: It's here!
(appear: hand $) b: It's so small! / a looks at it for a long time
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
(grow)
[living room, day] b: Look how big it is! It's only Wednesday! / a: Stop feeding it.
b: You have to teach it something too! / a: I taught it {to be quiet|what this thing does all day anyway, 'to ...'}.
b: It's better at it than you! / a: I'm very proud. Don't tell it.
[hallway, evening] b: There's somebody at the door! / a: Somebody very big. / b: It's the mother!
a: Say it ate vegetables.
belief: makes the weather
[garden, day] b: I asked it for sun, and look! / a: It's July.
b: Snow, please! (snow) / a: Say thank you, and stop it.
a: Now rain. But only on {the loud neighbor|which neighbor deserves the rain: what annoys a about them, 'the ...'}. / b: That's not nice! / a: Only a little.
[garden, night] (rain) b: It's raining on us! / a: Fair.
[street, day] b: Everybody wants something now! I have a list! / a: What do they want? / b: To know who ordered the Mondays!
[living room, evening] b: Somebody ordered fifty-two of them! Who does that? (look)
a: I thought I'd get used to them.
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
b: One. (high_five)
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
(lights_on) b: There! It's not alone!
(multiply) b: Hello! / a: Now they're not talking.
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
[kitchen, day] (roll_in) b: It's behind me again! / a: It always stands there.
[living room, day] (roll_in) b: See? Now it's here! / a: That is a bit much.
[garden, day] b: Quick, hide with me! / a: Behind what? / b: Behind that. Oh no.
b: Maybe it likes {my smell|what exactly this thing could like about b}! / a: Let's not guess.
b: What do you want from me? (shake) / a: Quiet. It's answering.
a listens for a long time and nods / b: What did it say?
a: It wants you to stop following it.
unseen: belonged to somebody else before
[living room, day] b: There's a name on the bottom! Greg! / a: Who's Greg?
b: It only looks at {the wall|what in a home it would look at when it is sad} lately. / a: So it misses Greg. / b: Are you jealous?
a: No. What does Greg have? / b: A name on it.
b: We have to bring it back to him! / a: I'll get my coat. / b: You already have your coat on.
[street, evening] b: Hello, Greg! Look who's here! / a: He's at the window. He's very pale.
b: He closed the curtains! / a: He threw a note out. / b: What does it say?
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
[garden, night] (multiply) b: Look, they're all here!
[garden, night] a: That's {my glass|+something of a's that a guest of this thing would use}.
b: It looks so much fun in there! / a: It's our kitchen. We've been in there.
b: Somebody is waving at us! / a: They want {more ice|what a guest at the party of such a thing asks for}. / b: Why us?
a: Page two is the staff.
small_win: is famous
[street, day] b: Somebody wanted an autograph! / a: Yours? / b: No! Its!
a: What did it do? / b: It {stood there|what this thing does, in the past, two words}! / a: I do that too.
b: It said nothing for an hour, on television! / a: And? / b: They called it {a genius|a grand title from a critic, 'a ...'}!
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
[office, day] a: That's a bigger desk than mine. / b: It's your desk. It just looks bigger now.
a: Is there anything left for me? / b: It's thinking about it.
[living room, evening] b: You got a job! What is it? / a: Its old one. / b: What do you do?
a: I stand where it stood.
small_win: got rich overnight
[living room, day] b: It's rich now! / a: How rich? / b: It bought our street! / a: With us in it?
[living room, evening] (roll_in) b: It only visits us on Sundays now! / a: Sit up straight. It's here.
b: It brought us {old bread|+a cheap present that a rich one of this kind would bring}! It's so generous! / a: That's from our kitchen.
b: It wants a photo with us! For charity! / a: What do we have to do? / b: Look hungry!
[street, day] b: We're on a poster! A big one! / a: You look terrible. / b: Thank you!
a: What does it say under the photo? (look)
b: They only have each other.
possibility, they: are late for the {wedding; christening; family dinner; garden party}
[hallway, day] b: We're late for the $! / a: How late? / b: Twenty minutes!
a: Then we're early. They lie about the time. / b: Since when? / a: Since the last $.
b: You're right! The others come an hour later! / a: We can't be on time. They would worry.
[street, day] b: We walked round the block four times! / a: Once more. And look sorry.
b: The hour is over! Now we're really late! / a: Good. Run. It has to look real.
[garden, day] b: Sorry! There was {a cow on the road|the excuse of somebody who comes too late, 'a ...'}! (look) / b: Where is everybody?
a: This time they lied about the day.
offers, they: rob a {bank}
[office, day] b: Good morning! This is a robbery! / a: Only if it's not a bad time.
b: She says we need an appointment! / a: I told you.
b: She brought us {coffee|what a very friendly clerk brings to visitors}! / a: Nobody ever robbed her this nicely.
b: How much do we want to steal? / a: What do people usually take?
b: Thirty thousand! That's the popular one! / a: Then that. In a bag, please.
b: She needs our names! And two signatures! / a: Of course.
[street, day] (with: money bag) b: We did it! Run! / a: She's waving. / b: Wave back! (look)
[living room, evening] b: A letter from the $! They miss us! / a: Give it to me.
a: It wasn't a robbery. It's a loan.
small_win, they: hang b's {drawing; painting} in the museum at night
[office, night] b: We're in the museum! What do we steal? / a: Nothing. We're bringing something. (with: normal painting)
b: My $! Right next to the old kings! / a: Quick. The guard is only {napping|what the guard does for a few minutes, a verb with -ing}.
[office, day] b: Somebody is standing in front of it! / a: He's looking for the bathroom.
b: Now there are ten of them! / a: That's the line for the bathroom.
b: One of them is crying! / a: It's a long line.
b: It has a price now! Two million! / a: Don't tell them that it's yours. / b: Why not? / a: Two million.
[living room, night] b: The museum was robbed! It's on the news! / a: What did they take? (look)
b: Everything except my $.
belief, they: stand in a line and don't know what for
[street, day] b: A line! Quick, get in it! / a: What is it for? / b: Nobody knows! It must be good!
a: I'll go home and get {a chair|what one needs when one waits very long, 'a ...'}. / b: Hurry! It could move!
[street, evening] b: News from the front! Something happened! / a: Did it move? / b: Somebody breathed in!
[street, night] b: The two behind us got engaged! / a: They met at noon. / b: The wedding is tomorrow! Same place!
[street, day] b: There are nine hundred people behind us! / a: Now it's too late to leave.
b: We're second! Only one man left! / a: Ask him. / b: Excuse me! What is this line for? (look)
a: He stopped to tie his shoe.
possibility, they: want to go to the {sea; mountains}
[street, day] (with: normal suitcase) b: Off to the $! Finally! / a: Did you turn off the iron? / b: I'll go and look!
b: It's off! Let's go! / a: And the {stove|another thing at home that one forgets to turn off}? / b: I'll go and look!
[garden, evening] (with: normal suitcase) b: I can see the $! There! / a: Did you lock the door? / b: Oh no.
[street, night] b: It was locked! / a: And the window? / b: I'll go and look!
[living room, night] b: Everything is off! Everything is locked! / a: Good. How was your holiday?
b: Short! But the iron was off! / a: It always is. (look)
a: We don't have an iron.
unseen, they: say that they are at the {sea; lake}, but they sit at home
[living room, day] b: Everybody thinks we're at the $! / a: Good. Then nobody comes to visit.
b: Even the neighbors are gone! They're in Rome! / a: Two whole weeks. Nobody.
b: My mother wants a photo from the $! / a: Stand in front of the lamp. That's the sun.
b: Now she wants to hear the waves! / a: {I'll flush|how a makes the noise of waves at home, 'I'll ...'}.
[living room, night] b: There's a light next door! Burglars! / a: We can't help. We're at the $.
b: They're eating soup! In their coats! / a: What kind of burglars eat soup? (look)
b: They saw us! They're waving! / b: It's the neighbors!
a: So that's what Rome looks like.
unseen, they: go camping in their own garden
[garden, night] b: Camping! Just us and the wild! / a: Our house is right there.
b: Did you hear that? An animal! / a: That was your stomach.
b: There! In the house! It turned on the light! / a: Then it wasn't your stomach.
b: It's {brushing its teeth|what one does at home before bed, a verb with -ing}! / a: It's cleaner than we are.
b: Now it's lying in our bed! / a: Quiet. Don't wake it.
b: We have to go in there! / a: In there? At night? It's wild in there.
[garden, day] b: It's coming out! / a: Don't move. It's more scared than we are. (look)
b: It put up a sign! What does it say?
a: Please don't feed the campers.
belief, they: move away from a noise, which is b's {singing; drumming; yodeling}
[living room, day] b: I found us a new home! Without the noise! / a: What is that noise here, anyway?
b: No idea! It always starts when I'm $! / a: Strange.
[hallway, day] (with: normal cardboard box) b: The neighbors are helping us! They're so fast! / a: They're running.
(with: cake) b: They baked us a cake! There's something on it! / a: It says: finally.
[street, evening] b: They're dancing in the street! For us! / a: Don't look back.
[living room, night] b: Our new home! Listen! Nothing! / a: Nothing. It's beautiful. (look)
b: I'm so happy! I feel like $! / a: Wait.
a: It found us.
small_win, they: go to a's job interview together
[office, day] a: I'm here for the job. / b: I'm with her! She's a bit shy!
a: I'm not shy. / b: She practiced that!
b: He asks why you left your last job! / a: I'd rather not say. / b: She fell asleep!
b: He asks what you're good at! / a: I prepared something. / b: She's good at {sitting|what a really is good at, something lazy, a verb with -ing}!
b: Now the money! I told him it doesn't matter! / a: That was my only question.
b: He's laughing! He loves us! / a: Us?
[hallway, day] b: He made up his mind! (look) / b: He wants me. From Monday. Are you sad?
a: It's fine. I'm a bit shy. (pat: b)
belief, they: don't know what b's new job is
[living room, evening] b: My first day at work! It went so well! / a: What do they make there?
b: I didn't dare to ask! / a: Good. Never ask.
b: I said yes eleven times! And once {later|a word that sounds important in every meeting}! / a: You're a natural.
[office, day] b: I have a team now! They ask me things! / a: What do you tell them? / b: What do you think?
b: They clapped! One of them wrote it down! / a: Be careful. That's how it starts.
[living room, evening] b: I'm the boss now! Now I can't ask! / a: No. Now you really can't.
b: Come on! Somebody there must know! / a: No.
a: I've been there nine years. Nobody knows.
offers, they: go on a first date again after nine years
[street, evening] b: Hello! We've never met! / a: We live together. / b: Not tonight!
a: Fine. What do you do? / b: I'm a {pilot|an exciting job that b could never do}! / a: You get sick on a swing.
b: And you? What are you looking for? / a: My left glove. Since March.
b: You're so mysterious! Ask me something! / a: Do you snore? / b: Never! / a: Interesting.
[hallway, night] b: This is my place! I had a lovely time! / a: You have my keys.
b: I should tell you. I live with somebody. / a: Is she at home? (look)
b: No. She has a date tonight. (cheek_kiss: a)
small_win, they: cook for guests, and b has eaten it all
[kitchen, evening] a: The guests are here. Where is the soup? / b: I had to taste it!
a: All of it? / b: I wasn't sure! / a: And the roast? / b: I was very unsure!
a: Give them empty plates. Big ones. Say nothing. / b: They're looking at the plates! They're nodding!
b: They say it's {honest|a word that food critics love}! / a: Ask if they want more.
b: They want more! / a: Then give them more.
[kitchen, night] b: There's a line at the door! We're a restaurant! / a: How is the kitchen? / b: Very clean!
b: Table four is angry! / a: What's wrong with it?
b: There was a pea on his plate.
unseen, they: are on a diet and meet at the fridge every night
[kitchen, day] b: Day three of our diet! I'm so proud! / a: I don't even think about food.
[kitchen, dark] b: Who's there? / a: Nobody. I'm sleepwalking. / b: Me too!
a: Then pass me {the cheese|something good from the fridge, 'the ...'}. In your sleep. / b: You're so nice when you're asleep!
[kitchen, day] b: Day nine! We're so strong! / a: I dreamed of cheese.
[kitchen, dark] (with: candle) b: I set the table for us! With candles! / a: Is there dessert? / b: Three! (hearts)
[kitchen, day] b: Day thirty! We've gained four kilos! / a: That's the muscles.
b: You know what I miss? Eating together! (look)
a: See you tonight.
small_win, they: only want bread and get into a marathon
[street, day] a: We're only getting bread. / b: Why is everybody running? / a: The bakery closes at noon.
b: Somebody gave me water! / a: Nice neighborhood.
b: Now they're clapping! For us! / a: Don't look at them. Walk.
b: The bakery was on the left! / a: The street was closed. We'll go round.
[garden, day] b: We've been going round for three hours! / a: I smell bread. / b: That's {my shoes|what smells after a long run, 'my ...' or 'your ...'}!
[street, evening] b: You tore their ribbon! (confetti) / a: I'll pay for it.
b: You won! Everybody wants to hear something from you! / b: What do you want to tell the world? (look)
a: Where is the bakery?
belief, they: go to the doctor because nothing hurts
[office, day] a: Doctor, nothing hurts. / b: Since Tuesday! We're so worried!
b: He pressed everywhere! / a: Nothing. / b: Not even {the knee|a part of the body that always hurts, 'the ...'}?
b: He called another doctor! / a: They just look at me.
b: Now there are nine of them! / a: One of them asked for a photo.
[bedroom, night] b: What if I catch it? / a: You sneezed at dinner. You're fine.
b: Try to stand up very fast! / a: Ow. My back. / b: It hurts! You're healthy! (confetti)
b: What was it? What did the doctor say?
a: Happiness. It goes away by itself. (lean)
small_win, they: are at the museum, and people think that a is a statue
[office, day] b: Don't move! They think you're art! / a: I'm only waiting for you.
b: They turned on a lamp for you! / a: Finally. I was cold.
b: A man is explaining you! / a: What do I mean? / b: {Loneliness|what an art expert sees in a, one big word}! / a: I mean lunch.
b: A class is drawing you! One drew you smiling! / a: He'll fail.
[office, evening] b: They're closing! Come home! / a: It's quiet here. And warm.
[office, day] b: I bought a ticket. I miss you. / a: Don't touch the art. (look)
b: Something is written under you! What is it?
a: On loan. Back home on Sunday.
belief, they: are lost in the {forest; park; fog}
[garden, day] b: We're lost in the $! / a: Since when? / b: Four minutes! / a: Then we live here now.
b: But our home! / a: This is our home. You're standing in the kitchen.
[garden, evening] b: I gave the trees names! That one is {Mother|a name for a tree that b loves like family}! / a: She has your hair.
[garden, night] b: What did a street look like? / a: Gray, I think.
[garden, day] b: People! With a map! They look so clean! / a: Tourists.
b: They ask where the exit is! / a: There's no exit. Give them a berry.
b: They left! Between those two bushes! (look) / b: What's behind there?
a: The parking lot. We don't talk about it.
unseen, they: are watched by the neighbors like a television show
[living room, evening] b: The neighbors are watching us! With popcorn! / a: What's on? / b: Us!
a: Then sit up. What did we do yesterday? / b: You looked for {the scissors|something small that everybody always looks for, 'the ...'}! / a: Strong episode.
b: They look bored! Do something! / a: I'm building tension.
b: I fell over the table! They're clapping! / a: Cheap. But it works.
[living room, night] b: They brought friends! And chairs! / a: Now cry. I'll look out of the window.
[living room, evening] b: They're not looking! They changed the window! / a: What are the others showing?
b: They have a baby!
a: A baby. In season one. Cheap.
offers, they: are at the wrong wedding
[garden, day] b: What a beautiful wedding! / a: Who are these people? / b: No idea! Ours is next door!
a: How is the food here? / b: Very good! / a: Then we know them.
b: They ask who we belong to! / a: To the buffet.
b: I made a speech! Everybody cried! / a: What did you say? / b: That I'll never forget {Linda|a first name}! / a: Who is Linda? / b: No idea!
[garden, evening] (with: flowers) (hearts) b: I caught the flowers! / a: Good. We should go over there now.
b: Whose wedding is it over there, anyway? (look)
a: Ours. After the cake. (kiss)
belief, they: plan a surprise party, and a knows everything
[living room, day] b: Tonight at eight I'll surprise you! / a: Thank you for telling me.
b: You come in, and I scream! / a: How loud? / b: Like this! Aaah! / a: A little less.
b: And now your surprised face! (look) / a: That was it. / b: That was your normal face!
b: Again! With eyebrows! / a: Those are my eyebrows.
[living room, dark] b: It's eight! Everybody is hiding! / a: I can see {an elbow|what one sees of a guest who hides badly, 'a ...' or 'an ...'}.
b: Surprise! (lights_on) / b: Happy birthday! (confetti) / b: You're crying! You really didn't know?
a: No. It's not my birthday.
offers, they: bet about who does the dishes
[kitchen, day] b: I bet it rains today! / a: For what? / b: One week of dishes! / a: Fine.
[garden, day] (rain) b: I win! / a: Double or nothing. It stops by noon.
[garden, evening] (rain) b: Two weeks! / a: Double or nothing. The {mailman|somebody who comes to the house} smiles today.
b: He never smiles! Four weeks! / a: Double. / b: For what? / a: I don't care any more.
[kitchen, night] b: Ninety times! You wash until the year three thousand! / a: Are you sure? / b: I have it in writing!
b: Look at that pile! When do you start? (look)
a: I have until three thousand.
small_win, they: play a board game, and b takes it very seriously
[living room, evening] b: You're in prison! For three rounds! / a: Fine. / b: No, the real one! The kitchen!
[kitchen, evening] a: There's cake in here. / b: Suffer!
b: I bought your {bed|a thing at home that a loves}! For forty! / a: I was going to use that.
b: And the hallway! You pay to get out! / a: I'm staying in. There's cake.
[living room, night] b: I own the whole home! I win! (confetti) / a: Congratulations.
(lights_off) b: The light went out! / b: And the water is cold! And something is dripping! / b: Do something! (look)
a: That's the owner's problem.
unseen, they: have a secret
[living room, day] a: Somebody in this home can't keep a secret. / b: No! Who?
a: That's the secret. Don't tell anybody. / b: Never!
[street, day] b: I only told the mailbox! / a: Mailboxes are open.
b: And the {baker|somebody in town who talks to everybody all day}! And his line! / a: How long was the line? / b: Round the corner!
[living room, evening] b: It was on the radio! / a: The secret? / b: Me, telling it!
b: Everybody wants to know who it is! / a: Do they have a guess? / b: They only smile at me!
b: Now tell me! Who can't keep a secret? (look)
a: I wasn't sure until today.
small_win, they: learn a foreign language, but only one sentence
[living room, day] b: I speak Italian now! One sentence! / a: Which one? / b: That duck is too expensive!
a: When would you ever need that? / b: You'll see!
[street, day] b: I said it to the waiter! We paid half! / a: What did we have? / b: {Two coffees|a small order in a cafe that has nothing to do with ducks}!
b: And at the hotel! We got a balcony! / a: Say it again.
[office, day] b: I said it to a rich man! He's sweating! / a: Look at him. Don't blink.
b: He gave in! I signed! We shook hands! / a: What did we sign?
[street, evening] (with: big truck) b: The truck is here! / a: What's in it? (look)
b: Four hundred ducks. Very cheap!
possibility, they: find out that a can fly when nobody looks
[living room, day] a: I can fly. But only when nobody looks. / b: Do it! My eyes are closed! (look)
a: I was at the ceiling. / b: How was it? / a: {Dusty|what one finds up there, at the ceiling of a home, one word}.
b: Your hair is all messy! It's true! / a: That's the wind up there.
[garden, day] b: I invited people! Eighty! All with their eyes closed! / a: Ready? (look) / b: Bravo! Bravo!
a: One of them looked. / b: What happened? / a: I had to walk.
[living room, night] b: I have to tell you something. I looked. / a: When?
b: Every time. You were wonderful. (hug)
offers, they: have aliens at the front door
[hallway, day] b: Aliens! At our door! / a: We're not buying anything.
b: They come in peace! / a: Then they can leave in peace.
b: They offer {eternal life|the greatest thing that aliens could give}! / a: What does it cost? / b: Only a signature! / a: It's always only a signature.
b: Nobody opened! On nine planets! / a: Fine. Two minutes.
[living room, evening] b: They showed me photos of their children! / a: What did we buy?
b: Only a moon! A small one! / a: We don't have room for a moon.
[hallway, night] b: There's somebody at the door again! Different ones! (look)
a: Now they all know that we open.
person, they: live with a ghost that can't scare anybody
[hallway, night] b: A ghost! It said boo! / a: I heard it. A bit quiet.
b: Now it's sad! Say you were scared! / a: I was scared. / b: It doesn't believe you!
a: Tell it to try {the stairs|a thing in an old house that makes a scary noise, 'the ...'}. At three. / b: It's writing that down!
[bedroom, night] (lights_off) b: Oh! That was good! / a: Better. The breathing was too much.
b: You're smiling! / a: I taught it that.
[living room, day] b: It got a job! In a castle! / a: I'm proud. (look)
a: Since when? / b: Since Tuesday!
a: Then who was that last night?
possibility, they: hear that the world ends today
[living room, day] b: The world ends today! At six! / a: Before dinner? / b: Yes! / a: Then I won't cook.
b: I told the neighbors that I love them! / a: I told them the truth too.
b: I gave everything away! Even the couch! / a: I was going to sit on it. / b: Too late!
[hallway, evening] b: Ten seconds! Hold my hand! / a: You're holding {a spoon|something small that b holds by mistake, 'a ...'}.
(lights_off) b: Is it over? / a: It's dark, and I'm hungry. / b: So this is the end!
(lights_on) b: It's five past six! We're alive! (look)
a: Now I have to cook.
belief, they: build a {shelf; wardrobe; bed} with very exact instructions
[living room, day] (with: normal cardboard box) b: Step one! One of you says that it's easy! / a: This is easy. / b: It works!
b: Step two! The other one reads it upside down! / a: You're reading it upside down. / b: These are good instructions!
b: Step three! Somebody says {something about your mother|what makes every couple fight, 'something about ...'}! / a: I wasn't going to say it.
b: Step four! Don't talk for an hour! (look)
[living room, evening] (with: normal cardboard box) b: Step five! Say sorry! / a: Sorry. / b: Step six! Hug! (hearts)
a: And where is the $? / b: There are no parts in here! Only paper! / a: What does the box say?
b: For couples. Without $.
person, they: get a call for somebody else
[living room, day] b: Wrong number! He wanted Klaus! / a: And? / b: I said that Klaus is coming at four!
[living room, evening] b: I helped him {carry a piano|heavy work that one asks a friend for, a verb first}! He cried! / a: And Klaus? / b: Klaus is very popular now!
b: Klaus's mother called! I ate there! / a: Did she notice? / b: She says I look better than ever!
[living room, day] b: Klaus is getting married on Saturday! / a: To whom? / b: I'm so nervous!
b: The phone! You answer it! / a: Hello. Yes. One moment. (look)
b: What does he want?
a: It's Klaus. He asks how he's doing.
unseen, they: look after the neighbors' parrot
[living room, day] (with: bird) b: The neighbors' parrot! For one week! / a: Does it talk? / b: No! It's shy!
b: It said something! Not now, {Harold|a first name of an older neighbor}! / a: So that's how it is over there.
b: It said: the money is under the roses! / a: Which roses?
[garden, night] b: We're only looking! / a: Dig deeper. / b: It's not here! / a: Deeper.
[garden, day] b: They're back! They ask about the garden! / a: Moles. / b: They took the parrot home!
b: It never said a word about us! / a: It only repeats what it hears. / b: What did it hear? (look)
a: Dig deeper.
offers, they: pack for one night
[bedroom, day] (with: suitcase) b: One night! One {sock|the one small thing that b would take for a night}! / a: Good.
(swallow: lamp) a: The lamp? / b: It could be dark there!
(with: normal suitcase) (swallow: normal chair) a: The chair? / b: We could get tired!
(with: big suitcase) (swallow: big fridge) a: That was the fridge. / b: We could get hungry! (look)
a: You forgot the bed. / b: They have beds there!
[street, night] (with: big suitcase) b: It's a bit heavy! / a: A bit. (shake)
[office, night] (with: big suitcase) b: The hotel is full! No room for us! (look)
a: We brought ours.
belief, cake; pumpkin; teddy bear; cactus; pillow: gets bigger when they blink
[living room, day] (with: small $) b: Did it get bigger? / a: No.
(grow) b: And now? / a: No. (grow) (look)
b: Now! / a: You're standing closer. (grow)
[living room, day] b: It's bigger than you! / a: It was always bigger than me.
b: Your voice is so high! / a: So is yours.
[garden, day] (with: giant mug) b: Who put this giant mug here? / a: That's mine. From breakfast. (look)
a: It never grew. We're shrinking.
small_win, rubber duck; garden gnome; egg; teapot; traffic cone: becomes more when somebody counts
[living room, day] (with: small $) b: One! / a: Good.
(multiply) b: Nine!
[living room, day] a: Count again. (multiply) / b: And more behind the couch!
[bedroom, night] a: Never count again. / b: But how many are there now? (multiply) / a: Some.
b: That's not a number! / a: Exactly.
b: What time is it? / a: Don't. / b: Seven! (multiply) (look)
[living room, day] (with: small $) b: We have to say something! / a: Zero. (vanish)
b: I liked the first one.
unseen, they: go out for {milk; bread; butter}, and the front door leads somewhere else every time
[hallway, day] b: I'll get some $! (open: bedroom) / b: That's our bedroom. / a: Close it. Try again.
(open: office) a: Close it. That's my work. / b: You left the light on!
(open: garden) b: That's the garden! / a: The garden is behind the house. / b: Not today!
(open: kitchen) b: Our kitchen! / a: Is there any $? / b: No!
(open: living_room) b: Our couch! But we're not there! / a: We're out for $. (look)
b: I hope they bring some.
offers, they: tell each other the truth, but only in the dark
[living room, night] a: Turn the light off. (lights_off) / a: I broke your {cup|a small thing of b's that breaks easily}.
(lights_on) b: What? / a: Nothing.
(lights_off) b: I never liked your soup. / (lights_on) a: What? / b: It's delicious!
(lights_off) a: I hid your trumpet. / b: I hid your alarm clock. / a: Thank you.
a: I'm glad that you're here. (look)
(lights_on) b: What did you say?
a: Nothing. Turn it off again. (hold_hands)
person, bucket; trash can; toaster; mug; cactus: grows when somebody praises it
[living room, day] (with: small $) (grow) b: You're so beautiful! / a: Did it just grow?
(shrink) a: It's only a $. / b: Don't listen to her!
(grow) b: You're so clever! / a: Not again.
(shrink) a: It's average. / b: Say something nice to it!
(grow) a: It {holds water|what this thing does well, a verb with -s first}. / b: You see?
(grow) b: You're a king! / a: Now it doesn't fit through the door.
b: Quick! Say something mean!
(grow) a: I can't. I like it now. / b: You never say that to me! (look)
a: You'd hit the ceiling. (pat: a)
possibility, they: get everything they wish for, from above
[garden, day] (drop: hat) b: I wish I had a hat! / a: Coincidence.
(drop: cake) b: I wish I had a cake! / a: Don't wish for anything heavy.
b: Like what?
(drop: big piano) a: Like a piano. / b: That one was yours!
a: I wish somebody would {do the dishes|a boring job at home, a verb first}. (look)
b: Nothing. / a: Of course not. / b: Try something small!
(drop: pillow) a: Five minutes of quiet. / b: What's it for? (look)
a: Finally, somebody listens.
small_win, they: get confetti for everything
[hallway, day] (confetti) b: I closed the door! / a: Who's cleaning that up?
[living room, evening] (confetti) a: I'm only sitting here. / b: You sit so well!
(confetti) a: Now I'm doing nothing. / b: The best nothing ever!
[kitchen, evening] (confetti) b: You {opened a jar|something tiny that a does in the kitchen, a verb in the past first}! / a: I want to do something badly.
(confetti) a: I burned the soup. / b: Bravo!
[hallway, night] a: I cleaned the whole house. Alone. For you. (look)
b: Why is nothing happening?
a: Typical.
person, snowman: lives with them until winter
[garden, day] (with: big snowman) (shrink) b: The sun is out! It's spring! / a: It's getting smaller.
[living room, day] b: It lives with us now! Heating off! / a: For how long? / b: Until December!
a: I can't feel my face. / b: It feels so much better!
b: Windows open! / a: I'm wearing {four pairs of socks|something warm that nobody sees under a dress}. (look)
[living room, night] (shake) b: It's sweating! Stop breathing! / a: I'll do it outside.
a: It's warmer there, anyway. / b: Say hello to December! (look)
[hallway, night] b: You were gone so long! / b: Why do you smell of carrot?
a: The neighbors gave me a nose. (boop: b)
offers, they: order a small {pizza; cake}
[garden, day] (drop: normal $) b: I ordered a small $! / a: That's not small.
b: I called them! They're so sorry! / a: Good.
(drop: big $) b: Here comes the right one! / a: Call them again. (look)
b: They cried! / a: What did you say? / b: That it's a little too big!
(drop: giant $) b: This time it's perfect, they say! / a: Where is {the mailman|somebody who comes to the house, 'the ...'}?
b: Under the $! He says it's good!
[garden, evening] b: They're sending a new one! With an apology! / a: From where?
[garden, night] b: Why is it getting dark so fast?
a: Two steps to the left. Quickly.
belief, they: tidy up until nothing is left
[living room, day] (with: normal chair) b: I'm tidying up! Do we need this? / a: No. (vanish: normal chair)
(with: normal lamp) b: And this? / a: No. (vanish: normal lamp)
[living room, day] b: And the {curtains|something in a living room that one could do without, a word in the plural}? / a: Dust. Away with them.
[garden, day] (with: giant house) (vanish) b: That was the house! / a: Less to clean. / b: And the garden? / a: Too much work.
[space, night] b: Now it's really tidy! / a: Finally. (look)
b: And me? Do you need me?
a: Who else would ask? (hug)
person, teddy bear; kettle; toaster; lamp; pillow: is afraid of the storm
[bedroom, night] (with: small $) (shake) a: It's afraid of the storm. / b: Oh no!
b: Now it looks calm! / a: Inside, it's screaming.
a: It has to sleep in our bed. / b: In the middle? / a: Closer to me.
(lights_off) a: It wants you to {sing something|what calms somebody down, a verb first}. / b: Is it trembling? / b: No, wait. That's the bed.
(look) (lights_on) b: The storm is over! / a: It wants to be sure. (look)
b: It fell asleep an hour ago.
b: You can let go of my hand. (hold_hands)
belief, they: have a picnic, and it always rains on them
[garden, day] (with: basket) b: A picnic! Not a cloud in the sky!
(rain) a: My bread is swimming.
[living room, day] b: The sun is out! Go, go, go! / a: I just came in.
[garden, day] (with: basket) (rain) b: Maybe it's the {salad|+something that one takes to a picnic, no meat}! / a: It's us.
[hallway, day] (open: garden) b: The sun again! / a: I'll put one foot out. / b: Now?
[garden, day] (snow) a: Now I've made it angry. (look)
[hallway, day] (with: normal basket) (open: garden) b: The farmers left this at our door! / a: What's in it? (look)
b: A picnic. They need rain.
unseen, they: play hide and seek, and a doesn't hide
[living room, day] b: I'm counting to ten! Hide! / a: Good. (look)
b: I'm coming! Where are you? / a: Here. / b: Don't help me!
[kitchen, evening] b: She's not in the {oven|a silly place in a kitchen to look for a person}! / a: While you're in there: a sandwich. / b: Not now! I'm looking for somebody!
[street, night] (with: normal poster) (multiply) b: I put up forty posters! / a: That's a nice photo of me. / b: Have you seen her?
[living room, evening] b: Found you! On the couch! You're so good! / a: It's a gift. (hearts)
b: Now it's my turn to hide!
a: I'll count to a million.
possibility, pigeon: gets one crumb from b
[street, day] (with: small pigeon) b: One little crumb for it! (look) / a: It's looking at you.
(multiply) b: It brought friends!
[street, day] a: Don't. / b: Only one crumb each!
(multiply) a: How many crumbs do we have? / b: Enough!
[hallway, evening] b: Do you hear that? / a: Don't open the door.
[living room, night] (multiply) b: This one wants {your slice|something of a's from the dinner table, 'your ...'}! / a: It can have it.
(multiply) b: They're so quiet now. (look)
a: They're waiting. / b: That was the last crumb!
a: Don't say that so loud.
"""


# The jokes in which they text each other. Written like the ones above, but it begins with the rooms, [a: place, light] [b: place, light]; every line
# is a message until the first [place, light] of both: there they talk, and it comes out that they were close all along. (look) = a picture of who wrote
# last, waiting: with the three dots when the other one answers, else with "Seen"; right after that place, both of them with their phones.
TEXTS = """
offers, they: text each other because nobody wants to get up
[a: living room, evening] [b: living room, evening] b: Could you bring me some water? / a: I'm busy.
b: I'll give you {my dessert|something of b's that a would want}! / a: I already ate that. (look)
b: Everything I own! Eleven forty! / a: It's too far.
b: It's two meters! I measured! / a: Uphill. (look)
[living room, evening] (look) b: You're sitting right next to me!
a: Then it's just as far for you.
belief, they: text each other about a burglar in the kitchen
[a: kitchen, night] [b: bedroom, night] b: Wake up! There's a burglar in the kitchen! / a: What is he doing?
b: He's eating {the cereal|a food that one hears somebody eat}! I can hear it! / a: Does he sound dangerous? (look)
b: He's humming! / a: Is it nice? / b: Very! I'm coming down with the lamp!
a: Bring a spoon. (look)
[kitchen, night] (look) b: It was you! Why did you ask all that?
a: One never gets honest reviews.
possibility, they: text each other how much they miss each other
[a: living room, night] [b: living room, night] b: I miss you so much! / a: It's been four minutes.
b: What are you wearing? / a: {A blanket|something cosy and not at all exciting that one has on at home}. (look)
b: Me too! What else? / a: Crumbs. / b: You drive me crazy!
a: Your feet are cold.
[living room, night] (look) b: Now I miss texting you! / a: Give it four minutes. (lean)
person, they: text because they aren't talking to each other
[a: kitchen, evening] [b: kitchen, evening] b: I'm not talking to you any more! / a: For how long?
b: Until you say sorry! / a: For what? (look)
b: You threw away my {soup|a food that b makes, and not well}! / a: It was moving.
b: I'll never say another word to you! / a: Is that a promise? (look)
[kitchen, evening] (look) b: Pass me the salt. / a: So we're talking again?
b: Only about salt.
unseen, they: text each other, and b takes a for a secret admirer
[a: living room, night] [b: living room, night] b: Who is this? / a: Somebody who sees you every day.
b: How exciting! What do you like about me? / a: {Your hair|what a would like about b}. Not in the sink. (look)
b: I have to tell you, I live with somebody! / a: And? Any good?
b: Very grumpy! But so warm! / a: Go on.
[living room, night] b: My admirer! It was you! / a: You didn't save my number? / b: I was hoping for more!
a: Let's go back to grumpy. (hug)
belief, they: text each other about who is in the bathroom for so long
[a: hallway, day] [b: hallway, day] b: How long will you be in the bathroom? / a: Two minutes.
b: You said that an hour ago! / a: It's still true. (look)
b: I brought {a chair|what b would bring for a long wait, 'a ...'}! And a book! / a: Is it good?
b: Please! It's urgent! (look)
[hallway, day] b: You're behind me! Since when? / a: Since chapter two. / b: Then who is in there?
a: Nobody. You were first.
offers, they: haggle by text over a used {lamp; chair; mirror; teapot; guitar}
[a: living room, day] [b: living room, day] b: Hello! Is the $ still for sale? / a: Yes. Twenty.
b: It's beautiful! We have the same one! / a: Then why do you want it? (look)
b: Ours is {lonely|how a thing at home feels in b's eyes, one word}! / a: Thirty.
b: Deal! Where do I pick it up? / a: In the living room.
b: What a funny name for a street! (look)
[living room, day] (with: small $) b: Wait! That's our $!
a: Not until you've paid.
unseen, they: text a loud neighbor, without knowing who that is
[a: bedroom, night] [b: living room, night] a: Dear neighbor. Your music is very loud. / b: Thank you!
a: It's three in the morning. / b: It's my favorite song! Do you like it?
a: {The end|the only part of loud music that a calm person would like, 'the ...'}. (look)
b: Come over! There's cake! / a: What kind? / b: Chocolate! (look)
[living room, night] b: You're the neighbor! Which door is yours? / a: The bedroom. / b: Mine too! What a coincidence!
a: We should introduce ourselves some time.
"""


def _situations(text):
    """{engine: [(who: "", "they" or the things, what they do, [lines and marks, the last line too])]}"""
    out = {}
    for block in re.split(rf"\n(?=(?:{'|'.join(S.ENGINES)})[:,])", text.strip()):
        first, *steps = block.splitlines()
        engine, who, what = re.fullmatch(r"(\w+)(?:, ([^:]+))?: (.+)", first).groups()
        rows = [x.strip() for step in steps for x in re.split(r" / |(?<=\])|(?=\([a-z_]+(?:: [\w $]+)?\))|(?<=\))", step)]
        out.setdefault(engine, []).append((who or "", what, [x if x[0] in "[(" or x[1:3] == ": " else f"(look: {x})" for x in rows if x]))
    return out


SITUATIONS, TEXTS = _situations(SITUATIONS), _situations(TEXTS)
BLANK = re.compile(r"\{([^|{}]*)\|([^{}]*)\}")
CHOICE = re.compile(r"\{([^|{}]*)\}")


def _taken(what, rows, thing=""):
    """(what they do, the rows) with one of the {x; y} taken and in the place of every $; for a skit about a thing that is the thing."""
    if m := CHOICE.search(what):
        thing = random.choice(m[1].split("; "))
        what = CHOICE.sub(thing, what)
    return what, [x.replace("$", thing) for x in rows]


FILL = """You are a comedy writer. You get a tiny sketch about two people who share a home, with numbered blanks. In each blank stands what was there when the \
sketch was about something else, and what may stand there. Fill every blank anew, so that the sketch only works with {this}.
First "facts": six small true facts about {facts}.
Then three different fillings for each blank. A filling has 1 to 5 words and stands in the sentence exactly in the place of the old one: with the \
words around it, it must be correct, natural English. It is plain and concrete, and funny because it is so exact.
Reply with JSON only: {{"facts": ["..."], "blanks": {{"1": ["...", "...", "..."], "2": ["...", "...", "..."]}}}}"""

ABOUT = {False: ("this one thing: a {}", "a {} at home: what it does all day, its parts, its noise, what people do to it and with it, what it gets blamed for, "
                 "what it sees and hears"),
         True: ("this one situation: {}", "what this is like: who one meets there, what one needs, what people say there, what always goes wrong")}

CHOOSE = """You check the lines of a comedy sketch. For each number you get the line before it, some versions of the line, and the line after it. Throw out \
what isn't correct English, what makes no sense at once, and what doesn't answer the line before. Of the others take the one that is the funniest because \
it could only be said here. Reply with JSON only, the letter of the best version for each number: {"1": "A"}"""

FIT = """A viewer has an idea for a tiny comedy sketch about a and b, two people who share a home. You get a list of finished sketches, about a thing ("it") or about \
what a and b do ("they"). First \
decide what is in the middle of the viewer's idea: the one thing, animal or place. Then choose the three sketches that are closest to \
the idea, those whose last line would be \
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

STEPS = """You cut a viewer's idea for a tiny comedy sketch into scenes. It is about {a} and {b}, two people who share a home.
Reply with JSON only: {{"thing": "the one thing or animal in the middle of the idea, one or two plain words, never a person, empty when there is none", \
"scenes": [3 to 5 scenes in the order of the idea, nothing of it left out, nothing earlier than in the idea: {{"what": "one short plain sentence: what a viewer \
sees happen", "from": "the few words of the idea that this scene shows, copied exactly; empty when you made this scene up", "here": who is in the picture, \
"{a}", "{b}" or "both" (somebody who comes home later is not there before), "place": one of {places}, "light": the time of day, one of {lights}, \
"happens": mostly none, else one of {events}}}]}}"""

PLAN = """You plan a tiny comedy sketch about {a} and {b}, two people who share a home. It is a viewer's idea, and you get its scenes. One small ordinary object \
of the home is in it from the start. What somebody does with it, because of the matter, goes a bit further each time, and in the end it is the surprise. \
Everything can really happen; nothing magical, nothing at random. Reply with JSON only, one short plain sentence each: {{"matter": "what the matter is \
in this idea, and for whom", "first": "the object, and what somebody does with it at first because of that", "further": "how that has gone further with the \
same object later on", "turn": "what is different when the idea turns", "end": "what comes out about the object at the very end: a small funny fact \
that nobody has said before"}}"""

TELL = """You write the lines of a tiny comedy sketch. It is a viewer's idea, about two people who share a home:
{who}
You get the story, its scenes, and in each scene the numbered lines: who speaks, and what the line is for. Write all the lines. A stranger who only hears \
them has to understand the story: each line tells what somebody does, sees, wants or answers right now, and follows from the line before it.
A line is what the person says to somebody or to something: a question, an order, an answer, some news. Nobody describes what they do or feel \
at the moment, the viewer sees that. It has 3 to 8 words of natural spoken \
English, plain and exact, with things one can see. Only the first line says what the matter is, nobody else talks about \
feelings. No wise words, no poetry, nothing at random. a is dry, b is full of joy. Who is alone talks to the things at home as if they were guests, and \
nobody answers. A sound that somebody makes comes in two lines at most, and only from who makes it.
This is how such lines sound; it is another story, take nothing from it:
{like}
Reply with JSON only: {{"lines": {{"1": "...", "2": "..."}}}}"""

LAST = """You are a comedy writer. You get a tiny sketch whose last line isn't good yet. Write eight other last lines for it, all spoken by {who}, who answers the line \
before. Each brings back something from the first half, by its name: a thing somebody talked to, a question nobody answered, something somebody did. Now it is \
in a new light: it gets its answer, it has a consequence, or it turns out that {who} knows about it too. It is true to everything before it, and a viewer gets \
the joke at once. 3 to 8 words of natural spoken English, dry and exact. No feelings, no wise words, no new thing or person.
Reply with JSON only: {{"last": ["...", "...", "...", "...", "...", "...", "...", "..."]}}"""

FACES = """You direct a tiny comedy sketch. You get its lines with numbers. Reply with JSON only:
{{"title": "2 to 5 plain words that make curious and don't give the end away",{touch}
"song": one of {songs},
"size": how big the main thing really is, one of {sizes},
"faces": {{"1": "mood act", ...}}: the face of who speaks, for every line. Moods: {moods}. Acts, mostly talk: {acts}. a says the oddest things flat, \
without any expression, and is huffy, soft or shocked only at two or three lines. b shows everything, and changes the face with every line,
"props": {{"3": "thing"}}: for at most three lines another thing that the line names and that can stand in the room, one word of that line}}"""


TOUCH = """
"touch": what a and b do right after the last line, without a word: "none", or when it ends warmly for both of them, one of {touches},"""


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
    return re.findall(r"[^\W_]+", str(text).lower())       # of any alphabet


# ---- a sketch = rows: ("place", "kitchen", "night") | ("see", "shake"), ("see", "drop", "big piano"), "none" = they only look | ("a" or "b", line)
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
            alone = re.match(r"([ab]): ", m["place"])
            rows.append(("place", _known(m["place"], S.PLACES), _known(m["place"], S.LIGHTS, "day"), *(alone.groups() if alone else ())))
        else:
            what, _, name = m["see"].partition(": ")
            if what in S.TOUCHES:
                rows.append(("touch", what, name or "a"))
            elif event := "none" if what.lower() == "look" else _known(what, [*S.EVENTS, "with"]):
                rows.append(("see", event, name) if name and event != "none" else ("see", event))
    while rows and rows[-1][0] in ("place", "see"):         # nothing comes after the last line but a touch
        rows.pop()
    return [r for r in rows if r[0] != "touch" or r is rows[-1]]


def talk(rows):
    """The rows as text."""
    return "\n".join(f"[{(r[1] or 'living_room').replace('_', ' ')}, {r[2]}]" if r[0] == "place" else f"({': '.join(r[1:])})".replace("none", "look") if r[0] in ("see", "touch") else f"{r[0]}: {r[1]}" for r in rows)


def said(rows):
    return [r for r in rows if r[0] in ("a", "b")]


# Words of every other idea and every other sketch: they don't show that one is about the other, and a line with only them added is no new line
ORDINARY = set("""day days night nights evening morning noon today tonight tomorrow yesterday time times home house room place thing things something anything
nothing everything somebody anybody nobody everybody someone anyone everyone people person friend one two three four five first last next then than now
again always never ever only just very really still also even more most much many some any all other another each every whole little big small good bad new
old nice great well okay fine please yes who what when where why how which here there back out into over off about after before while until because she's
does did doing done make makes made take takes took come comes came goes going went gone getting got put says said tell tells want wants need needs like
likes look looks see sees know knows think thinks would could should will been being let ready start starts keep keeps""".split())
SMALL = set("the and are was were our your his her its for but too not can has have had with that this they them she him you from get gets".split())


def _marks(text, without=()):
    """The beginnings of the words that say something: "robbing" and "robbery" are one."""
    return {w[:4] for w in _words(text) if len(w) > 2 and w not in SMALL and w not in without}


def _names(idea, lines, least=2):
    """Do the lines name what the idea is about: so many of its own words, or all when it has fewer? (Yes when it has no words to look for.)"""
    wanted, there = _marks(idea, ORDINARY), _marks(" ".join(lines))
    return sum(any(x.startswith(w) for x in there) for w in wanted) >= min(least, len(wanted))        # ("rob" is in "robbery")


def _nameless(text, names):
    """The text without the names of the characters: a name is no thing, and says nothing about the idea, also when it is a word ("Poppy")."""
    each = "|".join(map(re.escape, sorted(names, key=len, reverse=True)))
    return " ".join(re.sub(rf"(?<!\w)(?:{each})(?:'s)?(?!\w)", " ", text, flags=re.I).split()) if names else text


def _sounds(about):
    """The noises of a character: the short words in quotes in what the user wrote about them ("ends sentences with 'zup zup'")."""
    found = re.findall(r"""(?<!\w)['"]([^\W\d_]{2,8})(?: \1)*[~.!, ]*['"](?!\w)""", S.clean(about), re.I)
    return {w.lower() for w in found} - ORDINARY - SMALL - {"no", "up"}


def _is_sound(word, sounds):
    """Also in a near spelling when it is long enough: a model writes "orruk" and "ork" for "orrk". A word of every day is none."""
    def near(sound):
        long = re.sub(r"(\w)\1*", lambda m: (m[0] if m[1] in "aeiou" else m[1]) + "+", sound)          # longer, one r less, a vowel between two consonants
        return re.sub(r"([^\Waeiou]\+)(?=[^\Waeiou])", r"\1[aeiou]?", long) if re.search("[aeiou]", sound) else long          # ("past" is no "psst")
    found = _words(word)
    return bool(found) and all(w in sounds or w not in ORDINARY | SMALL and any(len(s) > 3 and re.fullmatch(near(s), w) for s in sounds) for w in found)


def _silent(say, sounds):
    """The line without these sounds where a comma parts them from the rest, or alone. Any other stays: a wrong sound is better than half a sentence."""
    parts, had = [], False
    for part in re.split(r"(?<=[.!?])\s+", say) if sounds else ():
        end = re.search(r"[.!?]*$", part)[0]
        words = part[:len(part) - len(end)].split()
        heard = [_is_sound(w, sounds) for w in words]
        first, last = (heard + [False]).index(False), (heard[::-1] + [False]).index(False)
        if first == len(words):
            words = []
        elif last and words[-last - 1].endswith(",") and words[-last - 1].lower() not in ("say,", "says,", "said,", "goes,", "went,"):
            words = words[:-last]
        if words and first and words[first - 1].endswith(","):
            words = words[first:]
        had = had or len(words) < len(heard)
        if words:
            text = " ".join(words).rstrip(",")
            parts.append(text[0].upper() + text[1:] + end)
    return " ".join(parts) if had else say


def _in_character(rows, sounds):
    """The rows, everybody without the sounds that only the other one makes. sounds: (those of a, those of b)"""
    other = {"a": sounds[1] - sounds[0], "b": sounds[0] - sounds[1]}
    rows = [(r[0], _silent(r[1], other[r[0]])) if r[0] in other else r for r in rows]
    return [r for r in rows if r[0] not in other or r[1]]


def problem(rows, old, idea, names=(), sounds=((), ()), least=2):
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
    noise = {*sounds[0], *sounds[1]}                        # an old line with only a name, a sound or a small word more is still the old one

    def bare(x):
        x = _nameless(_silent(x, noise), {*names, *noise})
        return " ".join(_words(x)), _marks(x, ORDINARY)
    before = [bare(r[1]) for r in said(old)]
    kept = sum(any(flat == f or marks and marks <= m for f, m in before) for flat, marks in map(bare, lines))
    if kept > KEPT * len(lines):
        return f"still the old sketch, {kept} of its lines"
    if not _names(_nameless(idea, names), lines, least):
        return "nothing about the idea"
    return ""


# ---- no idea: a situation, a thing, and words that only fit this thing
def _id(situation):
    """The words by which a premise is known again: without what was chosen."""
    return " ".join(_words(CHOICE.split(situation[1])[0]))


def _new(items, past):
    """The items in any order, without what the last skits were about."""
    fresh = [x for x in items if f" {x} " not in past] or items
    return random.sample(fresh, len(fresh))


def _situation_of(avoid, find, texts=False):
    """[(engine, thing or "", premise, rows as text)]: one for each of the engines used least lately. None of the last AGAIN skits comes back.
    texts: one in which they text, and none of the last half of TEXTS."""
    jokes = TEXTS if texts else SITUATIONS
    stories = [x if isinstance(x, dict) else {"title": x} for x in avoid or []][-AGAIN:]
    if texts:
        stories = [x for x in stories if x.get("texts")][-sum(map(len, jokes.values())) // 2:]
    engines = [s.get("engine") for s in stories]
    past = " | ".join(["", *(" ".join(_words(s.get(k) or "")) for s in stories for k in ("title", "premise")), ""])
    fresh = {e: [x for x in items if f" {_id(x)} " not in past] for e, items in jokes.items()}
    out, things = [], []
    for engine in sorted(random.sample(list(fresh), len(fresh)), key=lambda e: (not fresh[e], engines.count(e)))[:ENGINES]:
        for who, what, rows in _new(fresh[engine] or jokes[engine], ""):
            fits = [""] if who == "they" else [t for t in _new(who.split("; ") if who else THINGS, past) if t not in things and find(t, "")]
            if fits:
                things += filter(None, fits[:1])
                what, rows = _taken(what, rows, fits[0])
                out.append((engine, fits[0], f"The {fits[0]} {what}." if fits[0] else f"They {what}.", rows))
                break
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


def _filled(situation, log, find, shown):
    """The rows of the situation with the blanks filled for its thing. Without an answer the blanks stay as they stand.
    shown {line: what it names and has to be seen} gets what stands in a {...|+...} now."""
    engine, thing, premise, rows = situation
    plain = [BLANK.sub(lambda m: m[1], x) for x in rows]
    at = [i for i, x in enumerate(rows) if BLANK.search(x)]
    if at:
        def numbered(i):
            return BLANK.sub(lambda m: f"[{at.index(i) + 1}: {m[1]}]", rows[i]) + "".join(f"     (blank {at.index(i) + 1} = {m[2].lstrip('+')})" for m in BLANK.finditer(rows[i]))
        sketch = "\n".join(numbered(i) for i, x in enumerate(rows) if x[:3] in ("a: ", "b: "))
        this, facts = ABOUT[not thing]
        r = _ask(llm.chat_json, FILL.format(this=this.format(thing or premise), facts=facts.format(thing)), f"The sketch: {premise}\n{sketch}", .8, max_tokens=700)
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
    for i in at:
        before, _, hint, after = BLANK.split(rows[i], maxsplit=1)
        if hint.startswith("+"):
            named = S._thing({"name": plain[i][len(before):len(plain[i]) - len(after)]})["name"]      # as a whole: the last word of "hot dog" is an animal
            shown.update({plain[i]: named} if find(named, "") else {})
    log(f"  [skit] {premise} " + " | ".join(plain[i] for i in at))
    return parse("\n".join(plain))


# ---- the user's idea: a sketch that works, told again
def _about_a_thing(idea, find):
    """Is the idea about a thing that does something ("my plant is a landlord")? Else it is about something they do, or that happens."""
    m = re.match(r"(?:the|a|an|my|our|your|this) ([\w-]+) (?:([\w-]+) )?\w", idea, re.I)
    return bool(m and (find(m[1], "") or m[2] and find(f"{m[1]} {m[2]}", "")))


def _offer(idea, find):
    """The situations for an idea, [(engine, "it" or "they", what they do, rows)]: about the same first, then of the same kind, then some others."""
    def alike(what):
        return len(_marks(idea) & _marks(what))
    kinds = {True: [], False: []}
    for engine, items in SITUATIONS.items():
        for who, what, rows in items:
            what, rows = _taken(what, rows, who.split("; ")[0])
            kept = []                                       # the things of its marks aren't the idea's; in a skit about a thing, that one is there anyway
            for r in parse("\n".join(BLANK.sub(lambda m: m[1], x) for x in rows)):
                if r[0] == "touch":                         # it answers a last line that will be another one
                    continue
                named = r[0] == "see" and len(r) > 2 and r[2] not in S.PLACES
                if not named or who == "they" and r[1] != "with":
                    kept.append(r[:2] if named else r)
            kinds[who != "they"].append((engine, "they" if who == "they" else "it", what, kept))
    fits = _about_a_thing(idea, find)
    return [x for kind, count in zip((fits, not fits), OFFER)
            for x in sorted(random.sample(kinds[kind], len(kinds[kind])), key=lambda x: -alike(x[2]))[:count]]


def _middle(name, idea, names):
    """The thing in the middle of the idea as the AI says it, without the names: "Poppy" is somebody, what is left of "a poppy plant" has to be in the idea."""
    it = S._thing({"name": re.split(r",| and ", name)[0] if isinstance(name, str) else ""})["name"]
    left = S._thing({"name": _nameless(it, names)})["name"]
    return left if left == it or _marks(left) & _marks(idea) else ""


ENGLISH = set("the and we our my with she he his".split())       # not "is" or "to": words in other languages too


def _english(idea, names, steps):
    """Is the idea English? The lines always are; for another language the AI's own words for the idea have to count too."""
    return bool({"the", "and", "we", "our", "my", "with"} & set(_words(idea))) or _names(_nameless(idea, names), [x[3] for x in steps], 1)


def _retold(idea, english, people, names, sounds, find, log):
    """([(engine, thing, premise, rows)], is the thing alive)"""
    offer = _offer(_nameless(idea, names), find)
    r = _ask(llm.chat_json, FIT, "The sketches:\n" + "\n".join(f"{i}. {who} {what} ... {rows[-1][1]}" for i, (_, who, what, rows) in enumerate(offer, 1))
             + f"\n\nThe idea: {idea}", .2, max_tokens=300)
    it = _middle(r.get("it"), idea, names)
    chosen = [int(n) for n in dict.fromkeys(map(str, _get(r, "choose", list))) if n.isdigit() and 0 < int(n) <= len(offer)][:ENGINES] or [1, 2, 3]
    rule = RETELL.format(who="\n".join(f"{k}: {p}" for k, p in zip("ab", people)), places=", ".join(p.replace("_", " ") for p in S.PLACES), lights=", ".join(S.LIGHTS))
    words = f"{idea} {it}" if english else f"{idea} {it} {S.clean(r.get('about'))}"          # the lines are English, the idea may not be
    out = []
    for n in chosen:
        engine, who, what, old = offer[n - 1]
        told = [x for x in old if x[0] != "see"]            # what happens stays what it is
        question = f"The old sketch: {who} {what}\n" + "\n".join(f"{i}. {talk([x])}" for i, x in enumerate(told, 1)) + \
            f"\n\nThe viewer's idea: {idea}\nIn other words: {S.clean(r.get('about'))}\n" + (f"it = the {it}" if it else "")
        for _ in range(DRAFTS):
            new = _get(_ask(llm.chat_json, rule, question, .8, max_tokens=900), "rows", dict)
            rows = _in_character(_aligned(old, new), sounds)
            why = problem(rows, old, words, names, sounds) or _another(rows, _nameless(words, names))
            log(f"  [skit] like '{who} {what}' " + (f"- out: {why}" if why else f"... {rows[-1][1]}"))
            if not why:
                out.append((engine, it if it and find(it, "") else "", idea, rows))
    clear = [x for x in out if _names(_nameless(words, names), [r[1] for r in said(x[3])[:4]], 1)]          # a viewer knows at once what it is about
    return clear or out, r.get("alive") is not False


def _another(rows, idea):
    """Why it isn't the viewer's idea although its words are there, or "": a reader who doesn't know the idea says what the sketch is about."""
    v = _ask(story_editor.read, "A sketch", [f"{who}: {say}" for who, say in said(rows)])
    return "" if not v or not v["about"] or _names(idea, [v[k] for k in ("about", "problem", "ending")]) else "a cold reader finds another story in it"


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
            out.append(("place", _known(text, S.PLACES, row[1]), _known(text, S.LIGHTS, row[2]), *row[3:]))
        else:                                               # the model's own a or b counts: it may have moved a line
            out += [x for x in parse(text if re.match(r"\W*[ab]\s*:", text) else f"{row[0]}: {text}") if x[0] in "ab"][:1]
    return out


# ---- the user's idea as a story of its own
CALM = "none", "lights_off", "lights_on", "rain", "snow", "confetti", "hearts"          # what may happen without a thing
# "I'm humming a song" is no line, the viewer sees it. But people do say that they are going, and that they are the king
DOING = re.compile(r"""I(?:'m| am| \w+,) (?:\w+ly |just |still |now )?(?!(?:king|darling|(?:no|any|some|every)?thing|going|coming|bringing|getting|leaving|staying|waiting|
trying|listening|kidding|joking|asking|telling|buying|selling|working|counting|moving|taking|calling|paying)\b)\w+ing\b""".replace("\n", ""), re.I)
SPEAKS, ALONE = 12, 6                                       # lines of such a story; so many of one alone, each is a picture of its own


LONELY = re.compile(r"(?<!not )\b(?:alone|lonel\w+|lonesome|solo|(?:by|to) (?:her|him|them|my)sel(?:f|ves)|on (?:her|his|their|my) own|only one (?:awake|home|there|left)|nobody (?:else )?is home)\b", re.I)


DID = r"\w{2,}ed|put|took|ran|sat|made|went|held|gave|got|saw|stood|fell|threw|found|brought|told|said|hid|ate|kept|left|lit|hung|built|sang|stuck"


# "She hides her eyes!" is a stage direction too. "She wants the rent" is news: only what one could see counts.
# shortcut: not "it" and "they", a thing that shakes is a good line; who goes by they is caught by the name only
SEEN = re.compile(r"(?:she|he) (?:\w+ly )?(?:hides?|covers?|smiles?|laughs?|giggles?|jumps?|runs?|looks?|points?|waves?|nods?|shakes?|hugs?|kiss(?:es)?|grabs?|sits?|stands?|walks?|turns?|"
                  r"opens?|closes?|picks?|holds?|cr(?:y|ies)|dances?|sings?|whispers?|shouts?|screams?|sighs?|gasps?|stares?|blinks?|shrugs?|claps?|leans?|falls?|pulls?|pushes|drops?|hands?|puts?)\b", re.I)


def _tells(say, name):
    """Does somebody tell what they do, "I'm humming" or "Poppy looks at the lamp"? A name may be an ordinary word: "Will this work?" doesn't."""
    each = "|".join(map(re.escape, _words(name)))
    return bool(DOING.match(say) or SEEN.match(say) or each and re.search(rf"\b(?:{each})(?: (?:{each}))* (?:is|was|has|had|{DID}|\w+[^\Wis]s)\b", say, re.I))


SPOKEN = """Some lines of a tiny comedy sketch aren't spoken lines: they tell what somebody does, as a storyteller would. You get the sketch with numbers, and the \
numbers of those lines. Write for each what that person SAYS out loud to the other one at that moment instead: a question, an order, an answer, some news. 3 to 8 words of \
natural spoken English, no names, no sounds.
Reply with JSON only: {"lines": {"3": "..."}}"""


def _spoken(rows, own, log):
    """The rows, and where somebody tells what one of those who are there does ("Poppy hugged Basil tightly"), what is said instead; else the line is out.
    Alone one may talk about the other one. own: {"a": name, "b": name}"""
    def wrong(who, say, here):
        return any(_tells(say, own[p]) for p in (here if here != who else who))
    here, bad, n, out = "ab", {}, 0, []
    for i, r in enumerate(rows):
        if r[0] == "place":
            here = "".join(r[3:]) or "ab"
        elif r[0] in own:
            n += 1
            if wrong(*r, here):
                bad[i] = n, here
    if bad:
        new = _get(_ask(llm.chat_json, SPOKEN, "\n".join(f"{k}. {who}: {say}" for k, (who, say) in enumerate(said(rows), 1))
                        + "\n\nNot spoken: " + ", ".join(str(k) for k, _ in bad.values()), .7, max_tokens=300), "lines", dict)
        log(f"  [skit] {len(bad)} lines told a story instead of talking")
    for i, r in enumerate(rows):
        if i in bad:
            k, here = bad[i]
            say = S.clean(str(new.get(str(k)) or "")).replace('"', "")
            if not say or not S._short(say) or wrong(r[0], say, here):
                continue
            r = r[0], say
        out.append(r)
    return out


def _rare(rows, sounds):
    """A sound somebody makes is funny twice: the last two stay, out of the other lines it goes where a comma parts it."""
    left, out = {"a": 2, "b": 2}, []
    for r in reversed(rows):
        if r[0] in left:
            quiet = _silent(r[1], sounds["ab".index(r[0])])
            if quiet != r[1] and quiet:
                left[r[0]] -= 1
                r = (r[0], r[1] if left[r[0]] >= 0 else quiet)
        out.append(r)
    return out[::-1]


def _here(value, who, before):
    """Who is in the picture, "a", "b" or "ab", from what the model wrote. who: their names; before: who was there last"""
    text = " ".join(x for x in value if isinstance(x, str)) if isinstance(value, list) else str(value or "")
    here = set(_words(re.split(r"\(|\b(?:without|but|not)\b", text, flags=re.I)[0]))
    if here & {"nobody", "neither", "none"}:
        return before
    a, b = (set(_words(x)) for x in who)                    # a word of both names says nothing
    letters = here if here <= {"a", "b", "and", "only"} else set()
    return "".join(k for k, own in (("a", a - b), ("b", b - a)) if here & own or k in letters) or "ab"


def _steps(idea, people, names, log):
    """(does the idea have a course of its own, the thing in its middle or "", [(place, light, "a", "b" or "ab", what happens, event)])"""
    who = [p.get("name") or "" for p in people]
    if not set(_words(who[0])) - set(_words(who[1])) or not set(_words(who[1])) - set(_words(who[0])):
        who = ["the first one", "the other one"]            # names that one can't tell apart
    rule = STEPS.format(a=who[0], b=who[1], places=", ".join(S.PLACES), lights=", ".join(S.LIGHTS), events=", ".join(CALM))
    r = _ask(llm.chat_json, rule, f"The idea: {idea}", .2, max_tokens=600)
    steps, told, place, light, there = [], [], "living_room", "day", "ab"
    for x in _get(r, "scenes", list)[:5]:
        what = S.clean(_get(x, "what", str))[:160]
        if what and not S._bad(what):
            there = _here(x.get("here"), who, there)
            place, light = _known(x.get("place"), S.PLACES, place), _known(x.get("light"), S.LIGHTS, light)
            steps.append((place, light, there, what, _known(x.get("happens"), CALM, "none")))
            words = " ".join(_words(_get(x, "from", str)))
            if words and words in " ".join(_words(idea)) and not any(words in y or y in words for y in told):
                told.append(words)
    log(f"  [skit] the idea in {len(steps)} scenes, there: {', '.join(x[2] for x in steps)}; {len(told)} told by it")
    moves = len({x[2] for x in steps}) > 1                  # somebody comes or goes
    alone = not moves and bool(steps) and steps[0][2] != "ab"          # a joke for two would bring the other one in
    if any(x in _words(idea) for x in ("couch", "sofa")):   # there they sit in the evening and at night
        steps = [(x[0], "evening" if x[0] == "living_room" and x[1] in ("cosy", "dark") else x[1], *x[2:]) for x in steps]
    mine, other = (set(_words(who["ab".index(steps[0][2]) - k])) for k in (0, 1)) if alone else (set(), set())
    if alone and ENGLISH & set(_words(idea)) and not (other - mine - SMALL) & set(_words(idea)) and not LONELY.search(idea):      # it only names one of the two: the other is at home too
        steps, alone = [(*x[:2], "ab", *x[3:]) for x in steps], False
    course = alone or len(told) > (1 if moves else 2)       # (asked if there is one, the model says yes to every idea)
    if not course and moves:                                # nobody comes or goes in the idea: the model made that up
        steps = [(*x[:2], "ab", *x[3:]) for x in steps]
    return course, _middle(r.get("thing"), idea, names), steps


def _frame(steps, plan, matter):
    """(the rows of a story without its lines, what each line is for). Who comes later walks in and speaks first."""
    most = [4 if x[2] == "ab" or len(steps) < 4 else 3 for x in steps]
    most[-1] += 1
    count, lines = [2] * len(steps), min(SPEAKS, 16 - len(steps))          # (five scenes have more pictures)
    while sum(count) < lines and count != most:            # the end gets the first one more, then all in turn
        for i in (len(steps) - 1, *range(len(steps) - 1)):
            crowded = steps[i][2] != "ab" and sum(count) >= S.LINES[0] and sum(c for c, x in zip(count, steps) if x[2] != "ab") >= ALONE
            most[i] = count[i] if crowded else most[i]
            count[i] += count[i] < most[i] and sum(count) < lines
    rows, jobs, last, there = [], [], "a", steps[0][2]
    for i, (place, light, here, what, event) in enumerate(steps):
        comes = here.replace(there, "") if here == "ab" != there else ""
        if comes:
            rows.append(("see", "none"))                    # one more look at who is alone
        rows.append(("place", place, light, *([here] if here != "ab" else [])))
        there = here
        for k in range(count[i]):
            end, alone = i == len(steps) - 1 and k == count[i] - 1, "to the object, as if it could answer: " if here != "ab" else ""
            who = here if here != "ab" else comes if comes and not k else "ab".replace(last, "")
            if end:
                rows.append(("see", "none"))
            elif event != "none" and k == 1:
                rows.append(("see", event))
            rows.append((who, ""))
            jobs.append(f"the last line, the surprise, short and dry: {plan['end']}" if end
                        else "comes in, the first words" if comes and not k
                        else f"says what the matter is, with one of these words: {matter}" if not jobs
                        else "answers, and the object is still in it" if comes and k == 1
                        else f"{alone}{plan['first']}" if not i and k == 1
                        else f"{alone}{plan['further']}" if i == 1 and k == 1
                        else "what is new in this scene" if not k
                        else "to a thing at home, what comes of that" if here != "ab"
                        else "answers, and it leads on")
            last = who
    return rows, jobs


CHAT = "baba-bbab-|-aba"                                    # who writes, - = a look at who waits, | = from here on they talk
TEXTED = """

In this story {a} and {b} are apart and text each other. The lines 1 to {n} are text messages: short, about the matter, each an answer to the one before, and \
nobody says where they are. From line {m} on they talk aloud: it has come out that they were in the same room all along."""


def _chat_frame(steps, plan, matter):
    """As `_frame`, for a story in which they text. Each has the first room where the idea has them alone, else the one where it ends."""
    end = steps[-1][:2]
    rows = [("place", *next((x[:2] for x in steps[:-1] if x[2] == p), end), p) for p in "ab"]
    jobs = [f"says what the matter is, with one of these words: {matter}", f"answers: {plan['first']}", "answers, and it leads on", "answers, and asks for more", plan["further"],
            "one message more, before there is an answer", "answers, and it leads on", plan["turn"],
            "aloud, dry: what one of them sees now that they are in the same room", "aloud, answers", f"the last line, the surprise, short and dry: {plan['end']}"]
    for x in CHAT:
        rows.append(("place", *end) if x == "|" else ("see", "none") if x == "-" else (x, ""))
    return rows, jobs


def _told(idea, english, people, about, steps, thing, names, sounds, find, log, texts=False):
    """[(engine, thing, premise, rows)]: the idea scene by scene, in its own order; texts: as messages"""
    if len(steps) < 3:
        return []
    scenes = "\n".join(f"{i}. {x[3]}" for i, x in enumerate(steps, 1))
    plan = _ask(llm.chat_json, PLAN.format(a=people[0].get("name") or "a", b=people[1].get("name") or "b"), f"The idea: {idea}\nIts scenes:\n{scenes}", .7, max_tokens=300)
    words = idea if english else " ".join([idea, S.clean(plan.get("matter")), *(x[3] for x in steps)])      # the AI's own words count only when the idea isn't English
    plan = {k: S.clean(plan.get(k))[:200] for k in ("matter", "first", "further", "turn", "end")}
    frame, jobs = (_chat_frame if texts else _frame)(steps, plan, ", ".join(w for w in dict.fromkeys(_words(_nameless(words, names))) if _marks(w, ORDINARY)))
    who = "\n".join(f"{k}: {p}" for k, p in zip("ab", about))
    text, n, scene = [], 0, iter(steps)
    for r in frame:
        if r[0] == "place" and texts:
            text.append(f"[{r[1].replace('_', ' ')}, {r[2]}; " + (f"only {r[3]} is there, with a phone]" if r[3:] else f"a and b are there] {steps[-1][3]}"))
        elif r[0] == "place":
            x = next(scene)
            text.append(f"[{x[0].replace('_', ' ')}, {x[1]}; {'a and b are' if x[2] == 'ab' else f'only {x[2]} is'} there] {x[3]}")
        elif r[0] != "see":
            n += 1
            text.append(f"{n}. {r[0]}: ({jobs[n - 1]})")
    like = random.choice([_taken(what, rows)[1] for items in (TEXTS if texts else SITUATIONS).values() for who, what, rows in items if who == "they"])
    like = parse("\n".join(BLANK.sub(lambda m: m[1], x) for x in like))
    if texts:
        n = CHAT.split("|")[0].replace("-", "")
        text.append(TEXTED.format(a=people[0].get("name") or "a", b=people[1].get("name") or "b", n=len(n), m=len(n) + 1))
    out, own = [], {k: p.get("name") or "" for k, p in zip("ab", people)}
    for _ in range(OWN):
        new = _get(_ask(llm.chat_json, TELL.format(who=who, like=talk(said(like))), f"The idea: {idea}\nThe story:\n" + "\n".join(plan.values()) + "\n\n" + "\n".join(text), .7, max_tokens=700), "lines", dict)
        rows = _spoken(_in_character(_written(frame, new), sounds), own, log)
        why = problem(rows, like, words, names, sounds, 1)      # (its scenes are the idea's own)
        why = why or ("they tell what they do" if sum(_tells(say, own[k]) for k, say in said(rows)) > 2 else "")
        log("  [skit] its own story " + (f"- out: {why}" if why else f"with {len(said(rows))} lines"))
        if not why:
            named = thing not in ROOM and set(_words(thing)) <= set(_words(" ".join(r[1] for r in said(rows)))) and find(thing, "")
            out.append(("own", thing if thing and named else "", idea, rows))
    return out


def _written(frame, new):
    """The frame with its lines. Who speaks stays as it is: somebody may be alone."""
    out, n = [], 0
    for r in frame:
        if r[0] in ("a", "b"):
            n += 1
            say = re.split(r'"\s*,\s*\d+\.', str(new.get(str(n)) or ""))[0]           # (sometimes the next line is in it too)
            say = S.clean(re.sub(r"^\W*(?:[ab]\s*:\s*|\([^)]*\)\s*)+", "", say).replace('"', ""))
            r = (r[0], say) if say else None
        out += [r] if r else []
    while out and out[-1][0] in ("place", "see"):
        out.pop()
    return out


def _landed(sketch, sounds, log):
    """The sketch with the best last line: one of some that are written with everything before it in sight and bring something of it back, else its own."""
    *start, premise, rows = sketch
    who, old = rows[-1]
    lines = [r[1] for r in said(rows)]
    before, early = talk(said(rows)[:-1]), _marks(" ".join(lines[:len(lines) // 2 + 1]), ORDINARY)
    r = _ask(llm.chat_json, LAST.format(who=who), f"The idea: {premise}\n\n{before}\n{who}: {old}", .9, max_tokens=300)
    ends, had = [], {tuple(_words(x)) for x in lines}
    for x in _get(r, "last", list)[:8]:
        x = "".join(y[1] for y in _in_character([(who, S.clean(re.sub(r"^\W*[ab]\s*:\s*", "", str(x))))], sounds))
        if x and S._short(x) == x and not S._bad(x) and tuple(_words(x)) not in had and _marks(x, ORDINARY) & early:
            had.add(tuple(_words(x)))
            ends.append(x)
    best = ends[0] if ends else old
    if len(ends) > 1:
        random.shuffle(ends)                                # the model likes the first one best
        pick = _ask(llm.chat_json, CHOOSE, f"The sketch: {premise}\n{before}\n\n1.\nbefore: {lines[-2]}\n" + "\n".join(f"{k}) {who}: {x}" for k, x in zip("ABCDEFGH", ends))
                    + "\nafter: - (it is the last line, the surprise)", .1, max_tokens=60)
        n = "ABCDEFGH".find(str(pick.get("1")).strip()[:1].upper() or "-")
        best = ends[n] if 0 <= n < len(ends) else best
    log(f"  [skit] the last line: {'one of ' + str(len(ends)) + ' new ones' if ends else 'its own'}")
    return (*start, premise, [*rows[:-1], (who, best)])


def _follows(sketches, best, english, names, log):
    """(the first sketch, the best one before the others, that a cold reader can follow, why it is weak or ""). An idea's own story has only had its words
    counted: there the reader isn't told the idea, and has to find something of it."""
    seen = []
    for x in [sketches[best], *(s for i, s in enumerate(sketches) if i != best)][:READ]:
        blind = x[0] == "own" and english
        v = _ask(story_editor.read, "A sketch" if blind else x[2], [f"{who}: {say}" for who, say in said(x[3])])
        other = bool(blind and v and v["about"] and not _names(_nameless(x[2], names), [v[k] for k in ("about", "problem", "ending")], 1))
        if not v or v["share"] <= BROKEN and not other:
            return x, ""
        if other:
            log("  [skit] a cold reader finds another story in it")
            seen.append((True, v["share"], len(seen), x, "A reader finds another story in it than your idea."))
            continue
        log(f"  [skit] '... {x[3][-1][1]}' doesn't follow: " + story_editor.notes(v).replace("\n", "; "))
        seen.append((False, v["share"], len(seen), x, "Some lines don't follow: " + "; ".join(why or f"line {n}" for n, why in v["broken"][:3])))
    return min(seen)[3:]


# ---- the pictures
SEATS = {("bedroom", "night"): "bed", ("living_room", "evening"): "sit", ("living_room", "night"): "sit", "office": "counter", "kitchen": "counter"}
AT = {"hand": "table", "small": "table", "normal": "between", "big": "beside", "giant": "behind"}
FACE_ACTS = [x for x in S.ACTS if x not in ("hold", "walk_in", "walk_off", "text")]        # these need more than a face
ROOM = {"door", "window", "floor", "wall", "table", "bed", "couch", "house", "street", "light", "sun"}      # the places have their own
COMES, GOES = ("appear", "pop_up", "roll_in", "drop"), ("vanish", "fly_off")
OPEN = set("pudding cake pie soup salad jelly box carton basket bucket bowl cup mug pot pan bathtub tub sink nest bin crate bag hat boot shoe".split())      # one sees what is in it
NO = re.compile(r"\b(?:no|not|never|nobody|nothing|without)\b|n['’]t\b", re.I)
IN_IT = re.compile(r"([^\W_]+)(?:['’]s| is| are| was| were)?(?: \w+ing| stuck)? (?:in|inside|into) (?:the|our|my|your|his|her|their|an?) ([^\W_]+)", re.I)


def _sized(name):
    """(thing, size) of a mark: "big piano", or only "hat"."""
    size, _, thing = name.partition(" ")
    return (thing, size) if size in S.SIZES and thing else (name, "small")


def _in_it(say, find):
    """("shark", "pudding") of "The shark is in the pudding!", when there are models of both and the one is soft or open at the top; else None."""
    for m in IN_IT.finditer(say):
        guest, host = m[1].lower(), m[2].lower()
        if PW.singular(host) in OPEN and guest not in {host, "hole"} | ROOM | ORDINARY and not NO.search(say[:m.end()]) and find(guest, "") and find(host, ""):
            return guest, host


def pictures(rows, thing, alive, size, faces, props, find, before=0):
    """The rows as raw scenes for `mend`. A line and its answer are one picture, or two faces when the one before showed both; what happens
    comes with the line after it, or without words when a place or another mark follows. faces {number of the line: "mood act"},
    props {number of the line: another thing}; before = so many scenes come before these."""
    events = [r[1] for r in rows if r[0] == "see" and len(r) == 2]
    there = next((e not in COMES or e == "drop" for e in events if e in COMES + GOES), True)       # what appears later isn't there yet
    count, last, calm = 0, len(said(rows)), 3
    hero, sizes, many = (thing, size, alive), list(S.SIZES), ""        # many = the place where it multiplied
    happens = {r[1] for r in rows if r[0] == "see"}
    scenes, scene, silent, place, light, dark = [], None, False, "living_room", "day", False
    here = comes = ""                                           # who is alone, and who joins them; "" = both are there
    for row in rows:
        if row[0] == "place":
            alone = "".join(row[3:])
            here, comes = alone, "ab".replace(here, "") if here and not alone else ""
            if row[1] not in (None, place) and thing != hero[0]:         # what a mark brought stays where it is
                thing, size, alive = hero
            place, light, scene, dark = row[1] or place, row[2], None, row[2] == "dark"
            continue
        event, name = (row[1], row[2] if len(row) > 2 else "") if row[0] == "see" else ("none", "")
        if name and name not in S.PLACES and event != "swallow":
            thing, size = _sized(name)
            alive, there, many = thing == hero[0] and hero[2], True, ""
        if event == "with":
            scene = None
            continue
        if event == "lights_on":
            dark, light = False, "cosy" if light == "dark" else light
        full = scene and scene["lines"] and (len(scene["lines"]) > 1 or scene["lines"][0]["who"] == row[0] or count == last - 1)      # the last line is alone
        if row[0] == "see" or not scene or full or silent:
            pose = SEATS.get((place, light)) or SEATS.get(place, "stand")
            pose = "stand" if comes or here and pose == "bed" else pose          # one alone in bed is a picture of a blanket
            scene = {"place": place, "light": "dark" if dark else light, "event": event, "beyond": name if name in S.PLACES else "street", "things": [], "lines": [],
                     "a": {"pose": pose, "mood": "flat"}, "b": {"pose": pose, "mood": "soft"}}
            if here:
                scene["ab".replace(here, "")] = None
            scenes.append(scene)
        if row[0] == "see":
            there = there or event in COMES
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
            if who == comes:
                scene[who]["act"], comes = "walk_in", ""
        if thing and there and not scene["things"] and (many in ("", scene["place"]) or scene["event"] != "none"):          # (one alone would be wrong)
            at = "beside" if happens & {"grow", "shrink"} and size != "giant" else "between" if "swallow" in happens and AT[size] == "table" else AT[size]
            scene["things"].append({"name": thing, "size": size, "alive": alive, "at": at})
        prop = S._thing({"name": props.get(str(count))})["name"] if row[0] != "see" else ""
        pair = row[0] != "see" and _in_it(row[1], find)
        if pair and (thing in pair or not scene["things"] and scene["event"] == "none"):           # what the joke is about, or what happens to it, goes first
            guest, host = pair
            scene["things"] = [{"name": x, "size": size if x == thing else "small", "alive": alive and x == thing, "at": at}
                               for x, at in ((host, "table" if S.PLACES[place]["inside"] else "between"), (guest, "in"))]
        elif prop and prop not in ROOM and len(scene["things"]) < 2 and prop != thing and set(_words(prop)) <= set(_words(row[1])) and find(prop, ""):
            on_it = S.PLACES[place]["inside"] and find(prop, "").get("hold") and all(x["at"] != "table" for x in scene["things"])
            scene["things"].append({"name": prop, "size": "small", "at": "table" if on_it else "floor"})
        if event == "swallow" and name and scene["things"]:
            scene["things"].append(dict(zip(("name", "size", "at"), (*_sized(name), "floor"))))
        silent = row == ("see", "none")
        if event in GOES:
            there = False
        dark = event == "lights_off" or dark
        many = place if event == "multiply" else "" if event in GOES else many
        if event in ("grow", "shrink"):                         # and it stays like that
            size = sizes[min(max(sizes.index(size) + (1 if event == "grow" else -1), 0), len(sizes) - 1)]
            hero = (thing, size, alive) if thing == hero[0] else hero
    room = S.SCENES[1] - 1 - before - max(0, S.QUIET - sum(not s["lines"] for s in scenes))                  # `mend` needs some for itself
    out, met, wide = [], set(), []                              # wide: the scenes in which the thing has to be seen
    for i, s in enumerate(scenes):
        main = s["things"][0] if s["things"] else {"name": "", "size": ""}
        if main["name"] and s["lines"] and (main["name"] not in met or s is scenes[-1] and main["size"] in ("big", "giant")):
            wide.append(s)
        met.add(main["name"])
        if one := next((p for p in "ab" if not s["ab".replace(p, "")]), ""):       # alone: once whole, once the face
            s["view"] = f"close_{one}" if s["event"] == "none" and s not in wide and out and out[-1]["view"] == f"one_{one}" else f"one_{one}"
            out.append(s)
            continue
        if any(s[p].get("act") == "walk_in" for p in "ab"):
            wide.append(s)
        speak, after_both = [x["who"] for x in s["lines"]], bool(out) and out[-1]["view"] == "both"
        s["view"] = "both" if s in wide else f"close_{(speak or 'a')[0]}" if len(speak) < 2 and s["event"] == "none" and (speak or after_both) \
            else f"one_{speak[0]}" if len(speak) == 1 and after_both else "both"
        if len(speak) > 1 and s["event"] == "none" and after_both and s not in wide and len(out) + len(scenes) - i < room:
            out += [{**s, "lines": [line], "view": f"close_{line['who']}"} for line in s["lines"]]
        else:
            out.append(s)
    for x, y, z in zip(out, out[1:], out[2:]):                  # no room for more scenes, and the third one of both: a line moves up, and one face is left
        if [x["view"], y["view"], z["view"]] == ["both"] * 3:
            for to, off in ((y, z), (x, y)):
                if off["event"] == "none" and off not in wide and len(off["lines"]) == len(to["lines"]) == 2 and to["place"] == off["place"]:
                    to["lines"].append(off["lines"].pop(0))
                    off["view"] = f"close_{off['lines'][0]['who']}"
                    break
    return out


def texted(rows, thing, alive, size, faces, props, find):
    """`pictures` for a story in which they text: one scene for every message, of who writes it, in the own room (two in a row stay together)."""
    turn = next(i for i, r in enumerate(rows) if r[0] == "place" and len(r) == 3)
    rooms, scenes, event, count = {}, [], "none", 0
    for r in rows[:turn]:
        if r[0] == "place":
            rooms[r[3]] = r[1] or "living_room", r[2]
            continue
        if r[0] == "see" and r[1] != "none":
            event = r[1]
            continue
        last = scenes[-1] if scenes else None
        writes = "a" if last and last["a"] else "b"
        who = writes if r[0] == "see" else r[0]
        if r[0] == "see" or not last or not last["lines"] or who != writes or event != "none":
            place, light = rooms[who]
            pose = "sit" if SEATS.get((place, light)) == "sit" else "stand"
            scenes.append({"place": place, "light": light, "view": f"one_{who}", "event": event, "things": [], "lines": [], "a": None, "b": None,
                           who: {"pose": pose, "mood": "flat" if who == "a" else "soft", "act": "text"}})
            event = "none"
        if r[0] != "see":
            count += 1
            scenes[-1]["lines"].append({"who": who, "say": r[1]})
            if who == "b":                                  # who is calm is so in every message
                scenes[-1]["b"]["mood"] = _known(str(faces.get(str(count))), S.MOODS, "happy" if r[1].endswith("!") else "soft")
    later = [{str(int(k) - count): v for k, v in x.items() if str(k).isdigit() and int(k) > count and "phone" not in _words(v)} for x in (faces, props)]
    both = pictures(rows[turn:], "" if "phone" in _words(thing) else thing, alive, size, *later, find, len(scenes))
    if not both[0]["lines"]:
        both[0]["a"]["act"] = both[0]["b"]["act"] = "text"
    return scenes + both


# ---- the touch after the last line
NAMED = {                                                   # the last one that fits counts, so what says more comes later
    "hug": r"hug(?:s|ged|ging)?|embrac(?:e|es|ed|ing)", "lean": r"(?:cuddl|snuggl)(?:e|es|ed|ing)", "boop": r"boop(?:s|ed|ing)?", "high_five": r"high[- ]fiv(?:e|es|ed|ing)",
    "pat": r"(?:head[- ]?)?pat(?:s|ted|ting)?(?![^.!?]* (?:back|shoulder)\b)", "hold_hands": r"(?:hold(?:s|ing)?|held) hands|hand in hand", "kiss": r"(?<!chef's )(?<!chefs )kiss(?:es|ed|ing)?",
    "cheek_kiss": r"kiss(?:es|ed|ing)?(?=[^.!?]* cheeks?\b)",
}
TOUCHY = re.compile(rf"\b(?:touch\w*|{'|'.join(NAMED.values())})\b", re.I)
REFUSED = re.compile(r"\b(?:not?|never|nobody|none|without|cannot|instead|(?:refus|dislik|avoid|forbid|allerg|disgust|reject|stop|hat(?=e|ing)|ban(?=s|ned)|illegal|afraid|scared|dodg|escap|declin|pretend|fail|duck(?=s|ed)|gross)\w*|almost|nearly|hardly|(?:do|wo|ca|does|did|is|are)nt|too shy|tired of|runs? away|push\w*)\b|n['’]t\b", re.I)
# shortcut: English words only; for an idea in another language the relationship and the AI's answer are all there is
THEY = "they she he we i you both me us each".split()       # as the one who does it
THEM = r"each other|one another|they|them|her|him|me|us|you|both"
MORE = r"and|under|up|during|outside|at|in|on|when|while|until|after|before|because|as|so|then|again|back|good(?:bye|night)|now|once|anyway|but|too|tightly|softly|gently"
COLD = {"huffy", "shocked", "scared", "asleep"}             # after a last line with such a face nobody touches


def _touch(idea, people, find):
    """(a touch of the two that the idea names, who does it: "a", "b" or ""), ("", "") = none, None = the idea says no to it. "Hugs a cactus" is none."""
    if not TOUCHY.search(idea):
        return "", ""
    if REFUSED.search(idea):
        return None
    each = [{w for w in _words(p.get("name") or "") if len(w) > 1 and w not in SMALL} for p in people]
    each = [each[0] - each[1], each[1] - each[0]]
    names = "|".join(map(re.escape, sorted(each[0] | each[1]))) or "-"
    idea = re.sub(r"\b(?:the|a|my|our) (?:two(?: of (?:them|us))?|couple|girls|other(?: one)?)\b", "they", idea, flags=re.I)

    def whose(word):
        return next((p for p, own in zip("ab", each) if (word or "").lower() in own), "")

    def subject(text):
        """Who does it: a word for one of the two, "" = a thing, None = nobody is named."""
        text = re.sub(r"\b(?:in|at|on|by|under|behind|near|after|before|for|with|during|into|from|of|over) (?:the|a|an|their|our) \w+", " ", text, flags=re.I)
        for w in re.findall(r"[^\W_]+(?:'\w+)?", text.lower()):
            if whose(w) or w.split("'")[0] in THEY:
                return w
            if w in ("a", "an", "the", "my", "our", "your", "their", "his", "her", "this", "that") or w.endswith("'s") and w[:-2] not in ("it", "let", "there") or find(w, ""):
                return ""
        return None
    found = "", ""
    for do, words in NAMED.items():
        for m in re.finditer(rf"\b(?:{words})\b", idea, re.I):
            before = re.split(r"[.!?]", idea[:m.start()])[-1]
            to = re.match(rf"\W*$|[.,;:!?)]|\s+(?:(?P<by>from |by )|for |with |to )?(?P<who>{names}|{THEM})(?:(?:'s)? (?:cheek|nose|head|hand)s?)?(?=\W*$|[.,;:!?)]| (?:{MORE})\b)|\s+(?:{MORE})\b",
                          idea[m.end():], re.I)
            noun = re.search(r"(?:\b(?:a|an|the|their|one|another|big|little|long|quick|first|last|warm|tiny)\s+)+$", before, re.I)
            before = before[:noun.start()] if noun else before
            given = noun and re.search(r"\bg(?:ive|ives|ave|iving)\s+(.+?)\s*$", before, re.I)
            if not to or given and not re.fullmatch(rf"{names}|{THEM}", given[1], re.I):
                continue
            who = subject(re.split(r"[,;:]|\b(?:and|then|when|while|because|until|so|but|that|if|after|before)\b", before, flags=re.I)[-1])
            who = subject(before) if who is None else who
            if who == "" or who is None and to["who"] and before.strip():     # "strangers kiss them"
                continue
            by, other = whose(who), whose(to["who"]) or whose(given and given[1])
            if to["by"] or noun and re.search(r"\b(?:gets?|got|wants?|needs?|asks?)\b", before, re.I):          # who gets it is named first
                by, other = other, by
            found = do, by or "ba"["ab".index(other)] if other else by
    return found


# ---- the whole way
TEXTING = re.compile(r"(?<!no more )(?<!stop )(?<!stops )(?<!without )(?<!instead of )\b(?:(?:they|we|both|who|to|only|always|and) text|text(?:ed|ing)|texts(?! (?:of|on|in)\b)"
                     r"|text (?:messages?|each other|chat)|messag(?:e|ed|ing|es) (?:each other|one another)|(?:wrong|voice) messages?"
                     r"|chat(?:s|ted|ting)? (?:online|by phone|on (?:the|their) phones?)|group chat)\b", re.I)          # an idea in which they text


def write(idea, people, avoid, find, log=print, couple=False, texts=False, end=""):
    """A story (see skit_story), mended, without characters and seed, plus "engine" and "premise": keep them, a later `avoid` reads them.
    people: [{"name", "about", "related": are they, else the About text says it}] of a and b; avoid: the last stories, the newest last (or just their titles); find: skit_things.find.
    couple: they may kiss. An idea in which they do says so too; relatives never.
    texts: they text each other; an idea may say so too.
    end: one of S.TOUCHES that a story without an idea should end with; a joke's own goes first, and none comes after a COLD last face.
    NoStory with a sentence for the user when the AI can't be asked or writes nothing that can be used."""
    idea, alive, models, shown = S.clean(idea)[:300], True, find, {}
    names = {w for p in people for w in _words(p.get("name") or "") if len(w) > 1 and w not in SMALL}

    def find(name, looks=""):                               # somebody's name is no thing, whatever else it means
        return None if name and not _nameless(str(name), names) else models(name, looks)
    touch = _touch(idea, people, find) if idea else ("", "")
    couple = (couple or bool(touch) and touch[0] in S.KISSES) and not (names_kin(idea) or any(p["related"] if "related" in p else names_kin(str(p.get("about") or "")) for p in people))
    texts = texts or bool(TEXTING.search(idea))
    if idea:
        about = [f"{p.get('name')}, {S.clean(p.get('about')) or 'an ordinary grown-up'}" for p in people]
        sounds = [_sounds(p.get("about")) for p in people]
        course, middle, steps = _steps(idea, people, names, log)
        english = _english(idea, names, steps)
        sketches, alive = ([], True) if texts or course and len(steps) > 2 else _retold(idea, english, about, names, sounds, find, log)
        if not sketches:
            sketches, alive = _told(idea, english, people, about, steps, middle, names, sounds, find, log, texts), _about_a_thing(_nameless(idea, names), find)
    else:
        sketches = [(*x[:3], _filled(x, log, find, shown)) for x in _situation_of(avoid, find, texts)]
    if not sketches:
        raise NoStory("The AI wrote nothing that makes a skit. Try again, or say your idea in other words.")
    best = _ask(story_editor.best_of, [(x[2], talk(x[3])) for x in sketches], log=log, ties=True)
    (engine, thing, premise, rows), why = _follows(sketches, best, english, names, log) if idea else (sketches[best], "")       # the hand-built ones follow
    if engine == "own":
        engine, thing, premise, rows = _landed((engine, thing, premise, rows), sounds, log)
        rows = _rare(rows, sounds)
    if rows[-1][0] == "touch":
        *rows, (_, *touch) = rows

    may = idea and touch == ("", "")                        # (a joke built by hand has its touch, or none)
    ask = FACES.format(touch=TOUCH.format(touches=", ".join(x for x in S.TOUCHES if couple or x not in S.KISSES)) if may else "",
                       songs=", ".join(S.SONGS), sizes=", ".join(f"{k} ({v} m)" for k, v in S.SIZES.items()), moods=", ".join(S.MOODS), acts=", ".join(FACE_ACTS))
    r = _ask(llm.chat_json, ask, f"The sketch: {premise}\nThe main thing: {thing or 'none'}\n" + "\n".join(f"{n}. {who}: {say}" for n, (who, say) in enumerate(said(rows), 1)),
             .6, max_tokens=600)
    size = _known(r.get("size"), S.SIZES, "small")
    props = _get(r, "props", dict)
    if engine == "own" and ({"couch", "sofa", "bed", "under"} & set(_words(idea)) or any(r[0] == "place" and (SEATS.get(r[1:3]) or SEATS.get(r[1])) in ("sit", "bed") for r in rows)):
        pile = {"blanket", "blankets", "quilt", "quilts"}   # who sits has one on the lap; as a thing it is a big pile in front of them
        thing = "" if pile & set(_words(thing)) else thing
        props = {k: v for k, v in props.items() if not pile & set(_words(str(v)))}
    props.update({str(n): shown[f"{who}: {say}"] for n, (who, say) in enumerate(said(rows), 1) if f"{who}: {say}" in shown})
    faces = _get(r, "faces", dict)
    scenes = (texted if texts else pictures)(rows, thing, alive, size, faces, props, find)
    if (may or end and not idea and not touch[0]) and _known(faces.get(str(len(said(rows)))), S.MOODS) not in COLD:
        touch = _known(r.get("touch"), S.TOUCHES, "") if may else end, ""
    last = scenes[-1]
    if touch and touch[0] and last["a"] and last["b"]:      # who didn't say the last line answers it
        scenes.append({**S._after(last), "touch": {"do": touch[0], "by": touch[1] or "ba"["ab".index(rows[-1][0])]}})
    story, notes = S.mend({"couple": couple, "texts": texts, "title": r.get("title") or ("" if idea else premise), "song": r.get("song"), "idea": idea, "weak": bool(why), "why": why, "scenes": scenes}, [], find)
    for note in notes:
        log(f"  [skit] {note}")
    for key, p in zip("ab", people):
        for line in (x for s in story["scenes"] for x in s["lines"] if p.get("name")):
            line["say"] = re.sub(rf"\b{re.escape(p['name'])}\b", "{%s}" % key, line["say"], flags=re.I)
    del story["characters"], story["seed"]
    return {**story, "engine": engine, "premise": premise}
