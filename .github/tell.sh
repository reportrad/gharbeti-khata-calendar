# Opens one GitHub issue when a person should look, and closes it when a later run goes well. A problem that comes while
# it is open is added to it, once.
set -euo pipefail

title="The calendar needs a look"
open=$(gh issue list --state open --limit 100 --json number,title,author \
  --jq "map(select(.title == \"$title\" and .author.is_bot))[0].number // empty")

if [ "$SO_FAR" = success ] && [ ! -s problems.txt ]; then
  [ -z "$open" ] || gh issue close "$open" --comment "Solved: the latest run went well."
  exit 0
fi

[ "$SO_FAR" = success ] || echo "- The run stopped before it finished." >> problems.txt
cat problems.txt
if [ -z "$open" ]; then
  gh issue create --title "$title" --body "@$GITHUB_REPOSITORY_OWNER The look at the government's calendar needs a person:

$(cat problems.txt)

Phones keep the calendar they have, so nothing is broken. **What to do:** copy the link of this page into the chat with Claude.

[The run that found it]($GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID)"
else
  # A site that is silent has another reason each day, such as a page that is late or one that isn't there
  without_reason() { tr -d '\r' | sed 's/\(could not be read since [^:]*\):.*/\1/'; }
  said=$(gh issue view "$open" --json body,comments --jq '[.body, .comments[].body] | join("\n")' | without_reason)
  new=$(while IFS= read -r problem; do
    grep --quiet --fixed-strings --line-regexp -- "$(without_reason <<< "$problem")" <<< "$said" || echo "$problem"
  done < problems.txt)
  [ -z "$new" ] || gh issue comment "$open" --body "@$GITHUB_REPOSITORY_OWNER There is something new:

$new

[The run that found it]($GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID)"
fi
exit 1
