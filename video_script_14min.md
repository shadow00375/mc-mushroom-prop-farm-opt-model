# YouTube Script (~14 Minutes): "We Used Science & AI to Break Minecraft Mushroom Farming!"

- **Hosts / Style**: **Edward & Chloe** — high-energy Minecraft YouTuber duo banter, playful teasing, dramatic plot twists, plain English (no heavy math jargon).
- **Target Runtime**: **~14:00** (~2,050 spoken words at ~150 wpm, paced to match all **15 square slides** in `Downloads/Minecraft_Mushroom_Video_Slides/`).
- **Visual Cues**:
  - `[MC SCREEN]` = Live Minecraft screen recording
  - `[SLIDE XX @ MM:SS]` = Drop in the exact `1080×1080` square PNG from `Downloads/Minecraft_Mushroom_Video_Slides/`

---

## 0:00 – 1:15 | INTRO: The Mushroom Farm Disaster

`[MC SCREEN: Both characters standing in a flat mycelium world. Edward is proudly standing next to a tiny 3×3 clump of 9 red mushrooms spaced 2 blocks apart. Chloe stares at it holding a wooden hoe.]`

**EDWARD:** Hey guys! Welcome back to another Minecraft video—and today, we are solving one of the weirdest, slowest, most mysterious mechanics in the entire game: **mushroom farming!**

**CHLOE:** Wait, Edward—why are we staring at nine mushrooms that literally haven't moved since we started recording?

**EDWARD:** Because *this* is what happens when you plant mushrooms the normal way! Look—we waited FORTY-TWO MINUTES, fifty thousand game ticks, and you know how many new mushrooms grew?

**CHLOE:** Like... twenty?

**EDWARD:** **ZERO.** Literally zero! They are completely frozen!

**CHLOE:** Okay, that is actually tragic. So what's the plan—are we building a giant ugly redstone machine?

`[MC SCREEN: Edward flies up to reveal the gleaming 31×31 flat experimental farm surrounded by a crisp glass border at y = -60, with a clean grid of mushrooms inside.]`

**EDWARD:** Nope! Even cooler. We turned Minecraft into a **real science lab**. We built a custom server tracker, automatic planting scripts, a super-fast computer simulator, and a smart AI layout finder—and we ran **54 real, 42-minute Minecraft experiments**, tracking **1,274 actual mushroom spreads**!

**CHLOE:** Wait—54 runs times 42 minutes?! That's like **38 HOURS** of watching mushrooms grow!

**EDWARD:** All so *you* don't have to! By the end of this video, we're going to show you the exact best way to plant a `31×31` farm—and a **secret Minecraft rule** that literally **DOUBLES** your harvest on the exact same floor!

**CHLOE:** Ooh, I love a good Minecraft loophole. Let's jump right into it!

---

## 1:15 – 3:20 | PART 1: How Minecraft *Actually* Spreads Mushrooms

`[MC SCREEN: Edward walks around a single red mushroom on the mycelium floor, placing wool markers to show a 9×9 square around it.]`

**EDWARD:** Alright, before we can build the ultimate mushroom farm, we have to know how Minecraft actually decides when and where a mushroom grows. Most players think it's just "wait around and hope." Turns out, there are **five exact rules** running behind the scenes.

`[SLIDE 01 @ 1:25 → 01_slide_5_vanilla_rules.png]`

**CHLOE:** Okay, hit me with them—and keep it simple!

**EDWARD:** Deal! Rule one: **Random ticks**. Twenty times every second, Minecraft picks **3 random blocks** out of every `16×16×16` cube of blocks. That's 3 out of `4,096`.

**CHLOE:** So most of the time, the game isn't even checking your mushroom.

**EDWARD:** Exactly! Rule two: Even when the game *does* check your mushroom, it only has a **4% chance**—1 in 25—to even *try* to spread.

**CHLOE:** Four percent?! No wonder they take forever!

**EDWARD:** Wait, it gets worse! Rule three: **The crowding limit**. Minecraft checks a `9×9×3` box around the mushroom. If there are already **5 or more mushrooms of the same colour** inside that box, it goes "nope, too crowded" and stops! That's why my little `3×3` clump of 9 mushrooms grew *zero* new ones—they were already crowded on second one!

**CHLOE:** Ha! You literally suffocated your own mushrooms. What's rule four?

**EDWARD:** Rule four is the sneaky one almost nobody knows about: **the 4-step 3D random walk**. When a mushroom tries to spread, it doesn't just pick any random block in the `9×9` area. Instead, it takes **4 tiny random steps**—left, right, forward, back... **AND up or down!**

`[SLIDE 02 @ 2:15 → 02_slide_vertical_walk_fail.png]`

**CHLOE:** Wait—UP or DOWN?! On a flat farm, if it steps *down*, it hits the solid floor. If it steps *up*, it's floating in mid-air with nothing under it!

**EDWARD:** **BOOM!** Half the time it stays on the floor, a quarter of the time it steps up into empty air, and a quarter of the time it steps down into solid mycelium. So on a normal flat farm, **half of all steps automatically fail!** That cuts your real success rate in half—from 4% down to roughly **2% per check**—AND it makes new mushrooms bunch up super close to their parent!

`[SLIDE 03 @ 2:50 → 03_chart_9x9_heatmap.png]`

**CHLOE:** WHOA! Look at that heatmap! That bright dark-red ring right around the center!

**EDWARD:** That's **969 real spreads** from our Minecraft server! If mushrooms landed evenly across the `9×9` box, only **10%** would land in the 8 blocks touching the parent. In reality? **49.2%** land right next to the parent, and nearly **9 out of 10** land within 2 blocks!

**CHLOE:** That's actually so cool—you can literally *see* those tiny random steps in the heatmap!

---

## 3:20 – 5:15 | PART 2: Building the Automated Minecraft Science Lab

`[MC SCREEN: Flyover of the 31×31 farm. Cut to a quick screen capture of the terminal resetting the floor and building the glass border automatically in-game.]`

**EDWARD:** Now, if we want real proof—not just guesses—we can't be planting mushrooms by hand for 38 hours and losing count. So we built a fully automatic **6-step RCON lab** using remote server commands!

`[SLIDE 04 @ 3:40 → 04_slide_rcon_lab_workflow.png]`

**CHLOE:** Walk me through what's happening on screen right now—did the floor just reset itself?!

**EDWARD:** Yep! Step one checks that the server is running smoothly. Step two pauses mushroom growth, wipes the entire `31×31` floor clean, and builds a **1-block glass border** around the outside so mushrooms can't sneak out. Step three locks those chunks loaded so they stay active 100% of the time even if nobody stands nearby.

`[MC SCREEN: Watch the script auto-plant 24 red mushrooms one by one in a crisp grid across the mycelium floor.]`

**CHLOE:** Oh, that is *so* satisfying to watch! Pop, pop, pop, pop!

**EDWARD:** The moment the last mushroom lands, our script notes the exact in-game clock, turns growth back on, and starts waiting. Meanwhile, our custom server plugin—**MushroomLogger**—silently watches every single mushroom that grows and saves the exact parent block, new block, and time straight into a **CSV file**!

**CHLOE:** Wait—how do you know the final count is 100% right? What if the tracker misses one?

**EDWARD:** At *exactly* `50,000` in-game ticks—not a real-life stopwatch, exact Minecraft ticks—our finish script freezes growth and clears the mushrooms with `/fill`, which makes Minecraft itself report the exact count! And when we compared them? Our tracker matched Minecraft's count **969 out of 969 times**—100% exact!

**CHLOE:** Okay, I have to admit, that's a legit setup.

---

## 5:15 – 7:30 | PART 3: The Simulator & Teaching an AI to Search Layouts

`[SLIDE 05 @ 5:20 → 05_slide_why_simulate.png]`

**EDWARD:** Here's the problem, though. On a `31×31` farm, there are **198 different ways** to plant a single-colour grid—from 4 mushrooms up to 36 mushrooms, spaced 1 to 6 blocks apart. Testing every single one 200 times on a real server would take... **over three YEARS!**

**CHLOE:** Yeah, I am *not* waiting three years for mushroom stew.

**EDWARD:** Same! So we wrote a super-fast Python simulator (`mushroom_sim.py`) that follows those exact five Minecraft rules—skipping straight from one spread attempt to the next instead of waiting through empty ticks. That lets us run **200 virtual farms in about one second!**

**CHLOE:** Nice! So how does the AI actually pick the best layout?

`[SLIDE 06 @ 6:00 → 06_slide_bo_treasure_map.png]`

**EDWARD:** Think of our **Gaussian-process** search like an **unexplored Minecraft map**! When you first open a blank map, you only see the few chunks you've actually walked to—everything else is blank. First, the Gaussian process tests 10 spread-out starter layouts. From those 10 spots, it sketches out a smooth prediction for the rest of the map—plus how unsure it is about the blank areas. Then it asks: *"Which untested spot has the best chance of beating our current record?"* It tests that spot, updates the map, and repeats 16 times!

**CHLOE:** And how does it decide what's "best"? Just the biggest pile of mushrooms?

**EDWARD:** Almost! It scores **new mushrooms grown**, minus a small **cost for each starter mushroom** (so you don't waste 10 extra starters just to earn 1 extra mushroom), minus a small penalty for wild luck swings. Then it re-tests the top winners on **200 brand-new runs** so nobody wins just by getting lucky!

`[SLIDE 07 @ 6:45 → 07_chart_single_bo_map.png]`

**CHLOE:** Ooh, look at that giant dark purple zone at spacing 1, 2, 3, and 4!

**EDWARD:** Yep! Spacing 1 through 4 completely fails because of the `9×9` crowding limit—you *must* plant at least **5 blocks apart**. And look at that red star at the top right: **`36` mushrooms at spacing `5`**!

**CHLOE:** Wait—why spacing `5` instead of `6`? Isn't more room better?

**EDWARD:** Normally yes! But on a `31×31` farm, a `6×6` grid at spacing `6` pushes 20 outer mushrooms **right up against the glass wall**, where they waste spreads hitting the border! At spacing `5`, all 36 mushrooms sit **2 to 3 blocks inside the walls**, averaging **61.6** final mushrooms (**+25.6** new). And if you want a smaller farm, **`25` mushrooms at spacing `6`** fits inside with a 3-block wall gap (**45.1** final, **+20.1** new) and gets almost the exact same score with 11 fewer starters!

---

## 7:30 – 9:50 | PART 4: The Reality Check — 46 Real Server Runs & The 4% Proof

`[MC SCREEN: Quick montage of several real server runs finishing and mushrooms filling the 31×31 floor.]`

**EDWARD:** Okay, computer simulations are cool—but does ours *actually* match real Minecraft? To find out, we ran **46 full 50,000-tick tests** on the live server: **23 runs** starting with 24 mushrooms, and **23 runs** starting with 31 mushrooms.

**CHLOE:** Drumroll please... did it match, or did Minecraft embarrass us?

`[SLIDE 08a @ 7:55 → 08a_chart_empirical_histograms.png]`

**EDWARD:** Look at those green bars (real Minecraft server) sitting right on top of the blue bars (our simulator)—with **ZERO fudged numbers!**
- Starting with **24 mushrooms**: our model predicted **43.8**. Real Minecraft averaged **44.3**!
- Starting with **31 mushrooms**: our model predicted **53.5**. Real Minecraft averaged **52.8**!
They match almost to the single mushroom!

`[SLIDE 08b @ 8:30 → 08b_chart_boundary_cliff.png]`

**EDWARD:** And check out this cliff! The blue line shows new mushrooms per starter at spacing 6—look how it drops off a cliff the second you go from **25 to 26 mushrooms** and start touching the glass wall. And those two big green dots? Our real server runs confirming the exact same drop!

**CHLOE:** Wait—can we also check if that **4% spread chance** from the Minecraft Wiki is actually true?

`[SLIDE 09a @ 9:00 → 09a_chart_4pct_rule_proof.png]`

**EDWARD:** We checked! We slid the spread chance from `3.3%` to `4.7%` to see which number best fits all 46 real runs—and the curve bottoms out right at **4.0%**, confirming Minecraft's exact `1 in 25` rule!

`[SLIDE 09b @ 9:25 → 09b_chart_ring_clustering.png]`

**EDWARD:** And this bar chart proves why mushrooms bunch up: if spreading were flat and random across the `9×9` area, you'd see the red bars (only 10% next to the parent). Instead, real Minecraft (green) matches our 4-step 3D walk (blue)—nearly **50%** right next to the parent!

**CHLOE:** That's crazy accurate! So we're done, right? Plant `(36, 5)` or `(25, 6)` and call it a day?

**EDWARD:** ...Well, *almost*. Until we remembered ONE sneaky Minecraft rule.

---

## 9:50 – 12:15 | PART 5: THE PLOT TWIST — Mixing Red & Brown Mushrooms!

`[MC SCREEN: Chloe places a brown mushroom right next to a red mushroom on the mycelium floor and looks up at Edward.]`

**CHLOE:** WAIT A MINUTE! Earlier you said the `9×9` crowding limit only counts **5 mushrooms of the SAME COLOUR**!

**EDWARD:** Uh-huh... keep going!

**CHLOE:** So red mushrooms DON'T count toward brown mushrooms' limit... and brown mushrooms DON'T count toward red mushrooms' limit?!

**EDWARD:** **YES!!** They only block each other physically by standing on a tile so the other colour can't land on that exact block—and on a `31×31` floor with `961` blocks, almost 90% of the floor is still empty air!

**CHLOE:** Wait—so we can stagger a **Red grid** AND a **Brown grid** in the gaps between each other on the *exact same `31×31` farm*?!

`[SLIDE 10a @ 10:35 → 10a_chart_hybrid_distributions.png]`

**EDWARD:** We updated our simulator to test mixed Red + Brown farms—and LOOK at those four hills marching to the right!
- Best single-colour `25` mushrooms: **45** final.
- Best single-colour `36` mushrooms: **62** final.
- **`Preset Best` (25 Red + 25 Brown, spacing 6)**: jumps all the way to **89 final mushrooms** (**+39 new**)! Physical blocking between the two colours only costs about **4–5%** per mushroom!
- And **`Preset Max` (36 Red + 36 Brown, spacing 5)**: explodes to **120 final mushrooms** (**+48 new**)—literally **almost DOUBLE** the best single-colour farm on the exact same floor!

`[SLIDE 10b @ 11:25 → 10b_chart_hybrid_map_25_25.png]`

**CHLOE:** Oh!! Look at that staggered pattern—every brown mushroom sits dead-center in the gap between four red mushrooms!

`[MC SCREEN: Run python Rcon_hybrid/optimised.py --preset best live in Minecraft. Fly slowly over the 31×31 floor as 25 Red and 25 Brown mushrooms snap into a crisp checkerboard!]`

**EDWARD:** Right?! And we built a brand-new `Rcon_hybrid/` script pack that plants both colours automatically, waits `50,000` ticks, and counts red and brown separately at the end!

---

## 12:15 – 13:20 | PART 6: The Ultimate Live Test — Did It Actually Work?!

`[MC SCREEN: Show the finished Preset Best farm covered in ~90 red and brown mushrooms.]`

**EDWARD:** Now comes the moment of truth. Before we ever tested a single mixed farm on the real server, our simulator locked in its prediction for `Preset Best` (`25 Red + 25 Brown, spacing 6`): **88.73 final mushrooms**.

**CHLOE:** And you ran it live on the server?! How many times?

**EDWARD:** **8 full 50,000-tick runs**—tracking **305** brand-new spreads, 100% inside the farm!

`[SLIDE 11 @ 12:35 → 11_slide_live_preset_best_scorecard.png]`

**CHLOE:** **88.12 versus 88.73?!** That's off by **0.6 mushrooms!!**

**EDWARD:** Right?! Literally dead-on! Even better, look at Red versus Brown: Red averaged **43.75** (`+18.75` new) and Brown averaged **44.38** (`+19.38` new)—completely even! Compared to our single-colour `24`-mushroom farm (`+20.35` new), mixing Red and Brown gave us **+87% more new mushrooms** on the exact same `31×31` floor!

---

## 13:20 – 14:00 | OUTRO: 3 Rules for Your Survival World

`[MC SCREEN: Both characters standing in the middle of the lush 25R + 25B farm, tossing red and brown mushrooms into the air.]`

**EDWARD:** So next time you build a mushroom farm in Survival Minecraft, you don't need Python or a server plugin—just remember **three simple rules**:

`[SLIDE 12 @ 13:28 → 12_slide_3_survival_rules.png]`

**CHLOE:** One: **Space same-colour mushrooms 5 or 6 blocks apart**—never 4 or closer!

**EDWARD:** Two: **Stay 2 to 3 blocks off your walls** so they don't waste spreads hitting the border!

**CHLOE:** And three: **ALWAYS stagger Red and Brown mushrooms in the gaps between each other** to nearly double your farm for free!

**EDWARD:** All the code, the notebook, the server plugin, and the auto-planting scripts are linked down in the description if you want to test `Preset Max` (`36 Red + 36 Brown`) on your own server!

**CHLOE:** Smash that like button if you didn't know about the up-and-down random walk rule, tell us in the comments what Minecraft mechanic we should test next, and we will see you guys in the next video!

**EDWARD:** Bye guys!
