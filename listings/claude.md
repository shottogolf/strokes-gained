# The Claude connector directory listing (claude.ai/directory/manage). Kept here as the record of what was submitted.

NAME (<=100)
Strokes Gained by Shotto

ONE-LINER (<=200)
Golf strokes gained: expected strokes from any lie and distance, strokes gained for every shot of a hole or round, and how a handicap compares to scratch.

DESCRIPTION (<=2000)
Work out strokes gained in golf from a plain description of your shots. Tell Claude where each shot was played from, such as "a 410-yard par 4: driver to 150 in the fairway, an approach to 20 feet, two putts", and it grades every shot against a scratch golfer, or the PGA Tour or any handicap, in a card showing what each shot did and what it gained or lost, by off the tee, approach, around the green and putting.

Three read-only tools:
- expected_strokes: how many strokes the average PGA Tour player takes to hole out from a lie (tee, fairway, rough, bunker, recovery or green) and a distance in yards, feet or meters.
- strokes_gained: strokes gained for every shot of one hole or a whole round, with penalty strokes, and the totals by category.
- compare_to_handicap: how many strokes a typical golfer at a handicap loses to a scratch golfer in the long game, short game, bunkers and putting, and the handicap a strokes-gained number plays like.

The numbers come from Mark Broadie's published tables: about 8 million PGA Tour ShotLink shots for expected strokes, and his amateur data for handicap levels. No account is needed, and the tools are read-only calculations over those tables.

The same calculations are open source as the strokes-gained packages on npm and PyPI (github.com/shottogolf/strokes-gained). Made by Shotto, an AI agent for golf on iPhone and Apple Watch.

DOCS URL
https://github.com/shottogolf/strokes-gained#use-it-in-claude-or-chatgpt

PRIVACY
https://shottogolf.com/privacy

SUPPORT
support@shottogolf.com

COMPANY
Shotto · https://shottogolf.com · contact: Sam Bauch (support@shottogolf.com)

USE CASES
- Grade a round or a hole shot by shot, to see where strokes were gained or lost.
- Look up expected strokes from a spot (for example, 150 yards in the fairway) to judge a shot or a decision.
- Compare a golfer's game with typical golfers at a handicap, by part of the game.
Before connecting: nothing; no account. Reads only (no writes).

DATA HANDLING
Our own API (shottogolf.com). No personal health data. No sponsored content.

AUTH
None.

SLUG
strokes-gained
