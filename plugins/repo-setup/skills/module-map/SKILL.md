---
name: module-map
description: Builds or refreshes the module map of this repository, a private Artifact with one 3D view of its modules, source files, dependencies, test strength (the share of deliberate breakages the tests notice) and growth PR by PR. Use for "make a module map", "refresh the module map", "which parts have weak tests", "add this file to the map", when a [module-map] hook message asks for a refresh, or in Japanese 「モジュールマップを作って」「地図を更新して」「モジュールの地図」「全体の構造を見たい」「どこのテストが弱い？」「未分類のファイルを直して」. Not for a one-off architecture drawing. TypeScript repositories only.
argument-hint: "[setup | refresh]"
---

# module-map

The map is for someone who lets an agent write most of the code and wants to keep the overview. Scripts do all the reading and measuring; your part is the config file, the Artifact, and saying plainly what the map does not show.

Run the scripts from anywhere in the repository. Below, `map.py` stands for

```bash
CLAUDE_PLUGIN_DATA='${CLAUDE_PLUGIN_DATA}' python3 "${CLAUDE_PLUGIN_ROOT}/skills/module-map/scripts/map.py" <command> --config '${user_config.module_map_settings}'
```

They write to the plugin's data directory, fetch from origin, and on first use install a parser from npm, so a sandbox may have to let them through. A build can take minutes: run it in the background. The command in the config file comes from the repository and is run as it is; in a repository the user does not trust, show it to them first.

## Refresh

1. Note the Artifact's current version (its URL is `artifact` in the config file). Do this before building: it is what makes a refresh by another session show up as a conflict
2. `map.py build --out <session scratchpad>/module-map`
3. Publish `index.html` from that folder onto the same Artifact, on the version from step 1. If it is refused as stale, another session was faster: go back to step 1, and the build starts from the newest commit
4. `map.py published`, which tells the hooks what the map now shows
5. Write `record.json` to the Artifact's database at the path the build printed (`history/<commit>`), replacing a record already there. Past test strength cannot be rebuilt from git, so if it fails, say that this point of the history is missing

Then tell the user the link, the commit and PR it covers, and what changed that they would want to know: a red line, a file in no module, a file whose color got worse.

**Exit status 3** means the page was built but something could not be measured; the output says what and why. Publish it anyway, since what was not reached is gray, and tell the user what is missing. Running the build again continues where the time limit stopped it. Failing tests have to be fixed first. **Exit status 1** means there is no page: give the reason, and leave the Artifact alone.

## Setup

1. **Draft the config file** at `${user_config.module_map_settings}`. [references/config.md](references/config.md) has every field and an example. Read the design documents and the repository's own dependency rules before dividing it: a reader should recognize the modules from them. Write roles and labels in the user's language
2. `map.py check` shows how the files fall into the modules and what breaks the declared direction, in seconds. Fix the config until nothing is unclassified by accident
3. **Get the user's approval.** The division is the user's view of the system, so show the modules with their one-sentence roles and directions, and ask about the ones you were unsure of. For example: "`jobs/` runs both the nightly cleanup and the mail queue. One module or two?"
4. Build as in Refresh, and create a new private Artifact from `index.html`. Declare a database on it that only the owner can write (the page does not read it; the history records go there)
5. Put the Artifact's URL in the config file as `artifact`, then do steps 4 and 5 of Refresh
6. Offer to commit the config file. Until it is on the default branch, the one in the working tree is used

The map shows real file names and PR titles. It starts private; before the user shares it, remind them of that.

## Reading the map for the user

Green is not a pass mark: the breakages are mechanical (a flipped comparison, a removed call), and a file whose tests notice all of them can still let a dangerous behavior through. Light beams (changes often, under 80%) are where a new test helps most.

When a dangerous behavior of a file has been tried, by you or the user, add it to `dangerousCases` with the `sourceHash` that `map.py hash <file>` prints, so the map can say when the case is out of date. Record only what was really tried, whether the tests noticed or not.
