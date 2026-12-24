# Opens one GitHub issue when a person should look, and closes it when a later run goes well.
set -euo pipefail

title="The calendar needs a look"
open=$(gh issue list --state open --limit 100 --json number,title,author \
  --jq "map(select(.title == \"$title\" and .author.is_bot))[0].number // empty")

if [ "$SO_FAR" = success ] && [ ! -s problems.txt ]; then
  [ -z "$open" ] || gh issue close "$open" --comment "Solved: the latest run went well."
  exit 0
fi

[ -s problems.txt ] || echo "- The run stopped before it finished." > problems.txt
cat problems.txt
if [ -z "$open" ]; then
  gh issue create --title "$title" --body "@$GITHUB_REPOSITORY_OWNER The look at the government's calendar needs a person:

$(cat problems.txt)

Phones keep the calendar they have, so nothing is broken. **What to do:** copy the link of this page into the chat with Claude.

[The run that found it]($GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID)"
fi
exit 1
