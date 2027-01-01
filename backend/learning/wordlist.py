"""The words for the word of the day and the vocabulary quiz: useful, everyday words, a step above beginner's English.

The meanings are not here. They come from the offline dictionary (backend/dictionary), which lists several for most
words; where its first one is not the everyday one, the start of the right one stands after the colon."""
from __future__ import annotations

_WORDS = """
abundant; accomplish: to gain with effort; adamant; adapt; adept; adequate: sufficient; adverse; advocate
affluent: having an abundant; aggravate; agile; alleviate; allocate; aloof; altruistic; ambiguous: having more
ambitious; amend: to make better; amiable: diffusing; ample; amplify; anticipate; apathy; apparent
appease: make peace; apprehensive: in fear; arbitrary; arduous: difficult to; articulate: put into; aspire
assertive; assess; astonish; astute; attain: reach a point; audacious: disposed; authentic: not counterfeit
autonomous: existing; avert; avid: marked by; awkward: lacking; baffle; barren; benevolent; benign: pleasant
bewilder: cause; bias; blatant; bleak; bliss; boast; bold; bolster; brevity; brisk; brittle; burden; calamity
candid: openly; captivate; cater; cautious; cease; charisma; cherish; chronic: persisting; clarify; clarity
coax: influence; coherent; coincide: happen; collaborate; commend: present as; compassion; compel; competent
complacent; comprehensive; compromise: settle; concede; concise; condemn; condone; confide; conform; congenial
conscientious; consensus; consequence: the outcome; considerate; conspicuous; contemplate; contempt
contradict: deny; convey; conviction; cordial: politely; credible; crucial; culminate: reach the highest or; curb: the act of
cumbersome; curious: eager; curtail; cynical; daunting; deceive: cause someone; decisive; defer; deficient
deliberate; delicate; demeanor; denounce; depict: give a; deplete; derive: obtain from; despise; deter; detest
detrimental; devise; devote; diligent: characterized; diminish; discern; discreet; discrepancy; disparity; dispute
disrupt: throw; distinct; diverse; divulge; docile; dormant; dubious: open to; durable: capable; dwindle; dynamic
eager; eccentric; economical; ecstatic; elaborate; elated; elegant; elevate: raise from; eligible; eloquent
elusive: difficult to detect; embark: set out; embrace; emerge; eminent; empathy; emphasize; emulate
endeavor: attempt; endure; enhance: make better; enigma; enormous; ensure; entice; enthusiastic; envision
ephemeral; equitable; eradicate: destroy; erratic; essential; esteem: a feeling; ethical: conforming; evade
evident: capable; evoke; exaggerate; exasperate: make furious; exceptional: surpassing; exclude; exemplary
exert: make a great; exhilarate; expedite: process; explicit; exploit; exquisite: delicately; extravagant: recklessly
exuberant; fabricate: concoct; facilitate; fallible; fascinate; fatigue; feasible; feeble: lacking strength or
fervent; fickle; fierce; flaunt: display; flaw; flourish: grow; fluctuate: move or; fluent: expressing; foresee; forfeit
formidable; forthright; fortify; fragile; frantic; frivolous; frugal; futile; generous; genuine; gesture; gist
gloomy; gracious; gratify; gratitude; gregarious: instinctively; grumble: make complaining; gullible
hamper: prevent; haphazard: marked; harmonious; harsh; hasty; haughty; hazardous; heed: pay close; hesitate
hilarious; hinder: put at; hoax; homage; hospitable: disposed; hostile; humble: marked; humid; humility; hypothetical
idle; illuminate; imminent; immense; impartial: free from; impeccable; impede: block; imperative: some duty
impetuous; implicit; imply; impose; impromptu: with little; impulsive: without; inadvertent; incentive; incessant
indifferent; indignant; indispensable: absolutely; induce: cause to do; indulge: enjoy; inevitable; infer; ingenious
inherent; inhibit: limit; initiate; innate; innovative: being; inquisitive; insatiable; insight; insolent
instinct: inborn; integrity: moral; intricate; intriguing: capable; intrepid; intuition; invaluable; inventive
invigorate: give life; invincible; irate; irrelevant; irresistible: overpoweringly; itinerary: a proposed
jeopardize: put at; jovial; jubilant; judicious; keen: intense; kindle: cause to start; knack; laborious; lament
lavish; legible; legitimate: in accordance; lenient: not strict; lethargic; liable; linger: leave; literal: without
lofty: of imposing; longevity: the property; loyal: unwavering; lucid; lucrative; luminous; lure; lush; magnanimous
magnificent; mandatory: required; meager; meddle; mediocre; melancholy; menace; meticulous: marked by extreme
mimic: imitate; mingle; mitigate; moderate: not extreme; modest; momentous; monotonous; morale: the spirit; mundane
mutual; myriad; naive; negligent; negligible; negotiate; nonchalant; nostalgia; notable: worthy; notorious
novice: someone new; nuance; nurture; oblivious; obscure; obsolete; obstacle; obstinate; ominous; opaque; optimal
optimistic: expecting the best; opulent; ordeal; ornate; overcome: get on; overwhelm: charge; pacify; pamper
paradox; paramount; passionate; passive; peculiar; perceive; perceptive: having; perennial: recurring; peril
perpetual; perplex; persevere; persistent; persuade: cause; pertinent; pervasive; pessimistic; philanthropy
plausible; plight; poignant: keenly; poise: great coolness; ponder; postpone; pragmatic: guided; precarious: not secure
precaution: judiciousness; precede; precise; predicament; prejudice: a partiality; preposterous; prestige
prevail: continue; prevalent; pristine; procrastinate; prodigy; proficient; profound; prolific; prolong
prominent: conspicuous; prompt; prone; prosper; provoke: provide; prudent; punctual; quaint; quarrel; quench; quest: the act of searching; quirky
rapport; rational; ravenous; reckless; reconcile: come to; recuperate: get over; refine; refrain; refute: prove
reimburse; relentless: never; relevant; reliable: worthy of being; relinquish; reluctant: disinclined; reminisce
remorse; renowned; replenish; reprimand; resent; resilient; resolute; resourceful; restrain: prevent (someone
retain: secure; reticent; retrieve; revere: regard; revive: give; rigid; rigorous: demanding; robust; rudimentary
ruthless; sagacious; savor; scarce: deficient; scrutinize; secluded; seldom; sensible; serendipity; serene; shrewd
simultaneous; sincere; skeptical: marked; sluggish: slow and apathetic; soar; sociable; solace: comfort in; solemn
solitude: the state or; somber: grave; soothe: cause; sophisticated: ahead; spacious; sparse; spontaneous: said
sporadic; stagnant: not growing; steadfast: firm and; stern: severe and; stimulate: cause to be alert; strenuous; stringent
stubborn; sturdy: substantially; subtle; succinct; succumb; superficial: of little; superfluous: more than; suppress
surpass: be or do; susceptible; sustain; swift: moving; sympathy: sharing; tacit; tact; tangible; tedious
tenacious: stubbornly; tentative; thorough; thrifty; thrive; timid; toil: work hard; tranquil: not agitated
transient: lasting; transparent; treacherous; tremendous; triumph; trivial; turbulent; turmoil; ubiquitous
unanimous; uncanny: surpassing; undermine; unprecedented; upbeat: pleasantly; uphold: stand up; vague; valid
vanish: become; vehement: characterized; venture: proceed; verbose; verify; versatile: competent; viable; vibrant
vigilant; vigorous: strong; vindicate: clear of; virtue; vital; vivacious; vivid; volatile: liable
voracious: devouring; vulnerable: capable; wander; wary; weary: physically; whimsical; wholesome; wistful; withdraw
withstand; witty; yearn; yield: end resistance; zeal; zealous
"""

# word -> the start of the meaning to use ("" = the dictionary's first one)
WORDS: dict[str, str] = {}
for _item in _WORDS.replace("\n", ";").split(";"):
    _word, _, _sense = (_x.strip() for _x in _item.partition(":"))
    if _word:
        WORDS[_word] = _sense

# Close enough in meaning to argue about ("a severe experience": ordeal, or calamity?): never both in one question
_CLOSE = """
abundant adequate affluent ample enormous extravagant generous immense lavish lush magnificent opulent prolific spacious tremendous
affluent extravagant lavish lucrative opulent
barren deficient meager mediocre moderate modest negligible rudimentary scarce sparse
frivolous futile irrelevant mediocre mundane negligible superficial superfluous trivial
adamant assertive decisive obstinate persistent relentless resilient resolute rigid rigorous steadfast stern stringent stubborn tenacious
adept competent exemplary fluent ingenious innovative inventive proficient resourceful sophisticated versatile
astute curious ingenious inquisitive judicious perceptive pragmatic prudent rational sagacious sensible shrewd witty
cautious conscientious considerate deliberate diligent discreet judicious meticulous precise prudent punctual tentative thorough vigilant wary
aloof haughty hostile indifferent nonchalant oblivious passive reluctant reticent secluded timid
altruistic amiable benevolent benign congenial considerate cordial generous gracious gregarious hospitable jovial lenient loyal magnanimous sociable vivacious
ambiguous dubious elusive implicit intricate obscure opaque subtle tacit tentative uncanny vague
apparent articulate blatant candid coherent concise conspicuous distinct evident explicit legible lucid notable precise prominent succinct tangible transparent vivid
apprehensive cautious cynical frantic pessimistic reluctant skeptical tentative timid wary
assertive audacious bold hasty haughty impetuous impulsive insolent intrepid reckless
arduous awkward cumbersome daunting formidable intricate laborious rigorous strenuous tedious
ambitious avid dynamic eager enthusiastic exuberant fervent frantic insatiable keen passionate vehement vigorous zealous
ecstatic elated exuberant hilarious jovial jubilant optimistic upbeat vivacious witty
bleak cynical gloomy ominous pessimistic poignant solemn somber weary wistful
fierce formidable frantic harsh hostile indignant irate ruthless turbulent vehement volatile
adverse detrimental harsh hazardous hostile ominous precarious reckless ruthless treacherous turbulent volatile vulnerable
brittle delicate feeble fragile lethargic liable precarious prone sluggish susceptible vulnerable weary
agile brisk durable dynamic invincible resilient robust strenuous sturdy vibrant vigorous vital vivacious
complacent docile dormant idle indifferent lethargic nonchalant passive sluggish stagnant weary
agile brisk hasty imminent impetuous impromptu impulsive prompt punctual simultaneous spontaneous swift
chronic durable incessant monotonous perennial perpetual persistent relentless steadfast
arbitrary ephemeral erratic fickle haphazard impulsive sporadic spontaneous transient volatile whimsical
coherent equitable ethical impartial legitimate mutual rational unanimous valid
crucial essential imminent indispensable inherent invaluable mandatory momentous optimal paramount profound vital
distinct eccentric eminent exceptional notable notorious peculiar prominent quaint quirky renowned uncanny unprecedented
elegant exceptional exemplary exquisite impeccable intriguing irresistible lofty lush magnificent opulent optimal ornate pristine sophisticated
mediocre monotonous mundane pervasive prevalent tedious ubiquitous
frivolous hilarious naive preposterous quirky whimsical witty
authentic candid credible forthright genuine legitimate loyal plausible reliable sincere steadfast valid
credible eligible feasible hypothetical plausible viable
harmonious idle secluded serene solemn tranquil
articulate eloquent fluent verbose vivacious
avid insatiable ravenous voracious
docile fickle gullible lenient naive oblivious susceptible vulnerable
complacent haughty insolent lofty
humble modest timid
hasty inadvertent naive negligent oblivious reckless
economical frugal modest prudent thrifty
curious inquisitive intriguing
innate inherent
inevitable imminent liable prone susceptible
pertinent relevant essential
luminous transparent vibrant vivid
comprehensive meticulous thorough
benign robust vigorous wholesome
obsolete quaint
autonomous assertive
diverse versatile
burden calamity obstacle ordeal peril plight predicament turmoil
dispute quarrel turmoil
discrepancy disparity enigma nuance paradox
compassion empathy gratitude humility philanthropy rapport solace sympathy tact
bias conviction prejudice
esteem homage integrity prestige virtue
bliss lament melancholy nostalgia remorse solace
brevity clarity gist
insight instinct intuition knack prodigy
imperative incentive lure quest
charisma clarity demeanor gesture morale poise tact
apathy fatigue
consensus rapport embrace
contempt prejudice remorse
curb obstacle precaution
flaw forfeit
zeal quest morale
accomplish attain culminate flourish overcome prevail prosper surpass thrive triumph
aggravate disrupt exasperate hamper jeopardize menace provoke undermine
alleviate appease diminish gratify mitigate pacify reconcile soothe
allocate devote
adapt amend elaborate enhance refine
amplify bolster elaborate elevate emphasize enhance exaggerate fortify invigorate sustain
astonish baffle bewilder captivate fascinate overwhelm perplex
assess clarify contemplate discern infer perceive ponder scrutinize verify
cease quench refrain relinquish suppress withdraw
curtail deplete diminish dwindle vanish
coax compel deceive entice fabricate impose induce persuade provoke stimulate
condemn denounce despise detest grumble reprimand resent
compromise concede condone conform relinquish succumb withdraw yield
endure overcome persevere sustain uphold withstand
defer hesitate linger postpone procrastinate prolong
avert curtail deter disrupt exclude hamper hinder impede inhibit refrain restrain suppress undermine
evoke exhilarate induce initiate invigorate kindle provoke revive stimulate
embark initiate venture wander
articulate clarify confide convey depict divulge elaborate emphasize evoke illuminate imply
contradict denounce refute
coincide collaborate mingle negotiate reconcile
emulate mimic
cherish commend devote gratify indulge nurture pamper revere savor yearn
eradicate deplete exclude suppress
anticipate contemplate devise envision foresee infer precede
avert evade refrain
aspire endeavor persevere toil venture yearn
uphold verify vindicate commend
boast exaggerate flaunt
recuperate reimburse replenish retain retrieve revive
exert exploit expedite facilitate
derive retrieve infer
emerge soar elevate
"""
CLOSE: dict[str, set[str]] = {}
for _line in _CLOSE.split("\n"):
    for _word in _line.split():
        CLOSE.setdefault(_word, set()).update(_line.split())
