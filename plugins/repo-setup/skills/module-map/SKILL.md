---
name: module-map
description: Builds or refreshes the module map of this repository, a private Artifact with one 3D view of its modules (the components of the design map), source files, dependencies (red where the dependency rules forbid them), test strength (the share of deliberate breakages the tests notice) and growth PR by PR. Use for "make a module map", "refresh the module map", "which parts have weak tests", when a [module-map] hook message asks for a refresh, or in Japanese 「モジュールマップを作って」「地図を更新して」「モジュールの地図」「全体の構造を見たい」「どこのテストが弱い？」. Not for a one-off architecture drawing. TypeScript repositories only.
argument-hint: "[setup | refresh]"
last_reviewed: 2026-12-17
review_after: 2027-06-17
---

# module-map

The map is for someone who lets an agent write most of the code and wants to keep the overview. Scripts do all the reading and measuring; your part is the settings file, the Artifact, and saying plainly what the map does not show.

The map adds nothing to the design: its discs are the components of the design map that `repo-setup:design-flow` writes (step `structure`), with their one-sentence responsibilities, and its red lines are what the repository's dependency rules forbid (dependency-cruiser's config in the root folder). To change a module or a direction, change the map or the rules; the next build shows it. A component's id is its path under the root folder, as the disc's name is; a component with no source file there yet is drawn as planned.

Run the scripts from anywhere in the repository. Below, `map.py` stands for

```bash
CLAUDE_PLUGIN_DATA='${CLAUDE_PLUGIN_DATA}' python3 "${CLAUDE_PLUGIN_ROOT}/skills/module-map/scripts/map.py" <command> --settings '${user_config.module_map_settings}'
```

In a repository that holds several projects (the unit codebase-doctor audits), each project has its own map, settings file and Artifact, and every command below takes `--project <folder>`, the project's folder from the repository's top; leave it out when the repository is one project. The hooks follow each map on its own. For example, with `apps/billing` and `apps/shipping` in one repository, the billing map's commands end in `--project apps/billing`, its settings file is `apps/billing/.claude/module-map.json` (with the default `module_map_settings`), its `root` is written from `apps/billing` (`"root": "src"` covers `apps/billing/src`), and its design map has to be inside `apps/billing`.

They write to the plugin's data directory, fetch from origin, and on first use install a parser from npm, so a sandbox may have to let them through. A build can take minutes: run it in the background. The commands in the settings file come from the repository and are run as they are; in a repository the user does not trust, show them to the user first.

## Refresh

1. Note the Artifact's current version (its URL is `artifact` in the settings file). Do this before building: it is what makes a refresh by another session show up as a conflict
2. `map.py build --out <session scratchpad>/module-map [--project <folder>]`
3. Publish `index.html` from that folder onto the same Artifact, on the version from step 1. If it is refused as stale, another session was faster: go back to step 1, and the build starts from the newest commit
4. `map.py published --out <the same folder> [--project <folder>]`, which tells the hooks what the map now shows
5. Write `record.json` to the Artifact's database at the path the build printed (`history/<commit>`), replacing a record already there. Past test strength cannot be rebuilt from git, so if it fails, say that this point of the history is missing

Then tell the user the link, the commit and PR it covers, and what changed that they would want to know: a red line, a file in no component, a file whose color got worse.

**Exit status 3** means the page was built but something could not be measured; the output says what and why. Publish it anyway, since what was not reached is gray, and tell the user what is missing. Running the build again continues where the time limit stopped it. Failing tests have to be fixed first. **Exit status 1** means there is no page: give the reason, and leave the Artifact alone.

## Setup

1. **Check the design.** The build finds the design map the way codebase-doctor does (`.claude/architecture.json`, or the markdown file with a components and a boundaries heading). Without one, it stops and names `repo-setup:design-flow`: run its step `structure` with the user rather than dividing the code yourself; it also picks up a design document the repository already has. If the map's component ids are names rather than paths, every disc would be planned and every file unclassified, so propose to the user to name each component by its folder in the map. A component's children in the map (`core/domain` under `core`) are drawn as rings inside its disc. When the dependency rules tell apart files of one component that the map does not name (layers a rule starts from), the build stops and prints the rows to add: the child components and their boundaries rows, as the rules have them. Take those rows to the user through design-flow's step `structure` (they fill in what each child owns, and may change the rules instead); never keep a finer list of your own, since the map draws only what the design map names. A unit a rule draws inside another unit or a child is a third level the map cannot name: the rows put its files in the unit that holds it, and the build stops again until the user widens the rule to that unit or moves the inner unit up to be a child of its own, as the message says. `check` notes when fewer than about 5 or more than about 15 modules are drawn (components with code, a parent counted by its children); tell the user, since it often means that the components do not match how the code is divided
2. **Write the settings file** at `${user_config.module_map_settings}`, in the project's folder. It holds only what the design and the rules do not: the root folder, the test command, labels in the user's language. [references/settings.md](references/settings.md) has every field and an example. A settings file from before the design map (with `modules` or `mayUse`) makes `check`, `build` and `hash` print a note saying where each goes: move them into the design map with the user, then remove them
3. `map.py check [--project <folder>]` shows how the files fall into the components and which dependencies the rules forbid, in seconds. A file in no component is shown as unclassified; tell the user, since the fix belongs in the design map
4. Build as in Refresh, and create a new private Artifact from `index.html`, named by the `title:` line the build prints (the same pattern for every map, so they sort together). Declare a database on it that only the owner can write (the page does not read it; the history records go there)
5. Put the Artifact's URL in the settings file as `artifact`, then do steps 4 and 5 of Refresh
6. Offer to commit the settings file, or keep it outside the repository (the setting `module_map_settings` with `{repo}`). Until a committed one is on the default branch, the one in the working tree is used

The map shows real file names and PR titles. It starts private; before the user shares it, remind them of that.

## Reading the map for the user

Green is not a pass mark: the breakages are mechanical (a flipped comparison, a removed call), and a file whose tests notice all of them can still let a dangerous behavior through. Light beams (changes often, under 80%) are where a new test helps most.

When a dangerous behavior of a file has been tried, by you or the user, add it to `dangerousCases` with the `sourceHash` that `map.py hash <file> [--project <folder>]` prints, so the map can say when the case is out of date. Record only what was really tried, whether the tests noticed or not.
