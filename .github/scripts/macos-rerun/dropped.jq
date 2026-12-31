# Which jobs of a finished macos run to rerun: prints their ids, or nothing.
#   jq -r --arg tip <sha of main> --slurpfile run <run.json> -f .github/scripts/macos-rerun/dropped.jq <jobs.json>

# GitHub gave the job no runner, so nothing ran
def dropped: .conclusion == "cancelled" and .runner_id == 0 and (.steps | length) == 0;

[.jobs[] | select(.conclusion != "success")] as $unfinished
| $run[0]
# "failure": a run that a newer push replaced is "cancelled", though its jobs look dropped too.
# tip: a rerun joins the concurrency group of main and would cancel the run of a newer push.
# attempt: three at most, so a long shortage of Macs ends.
| select(.conclusion == "failure" and .head_sha == $tip and .run_attempt < 3)
# A job that ran and failed keeps the run red; the push that fixes it runs every job again
| $unfinished | select(all(dropped)) | .[].id
