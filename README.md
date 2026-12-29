# Nepali calendar file

The length of every Nepali month from 2000 to 2095, and the tithi of every day of the years whose official calendar is out. Phones download it from here and check its signature.

| File | What it holds |
| --- | --- |
| [calendar.txt](calendar.txt) | The calendar as plain text |
| [calendar-signed.txt](calendar-signed.txt) | The same, with a signature under it. This is the one phones download |
| [calendar-public-key.txt](calendar-public-key.txt) | The half of the key that checks the signature. It is not a secret |
| [sources.json](sources.json) | Which PDF each year was read from, when the committee’s site was last reached (`last_check`), and when the program last ran (`last_run`) |
| [panchanga](panchanga) | The program that keeps them up to date |

This is not a publication of the committee. Where it differs from the printed Panchanga, the Panchanga is right.

## Where it comes from

The tithis, and the month lengths of the years marked `official`, are read from the राष्ट्रिय पञ्चाङ्ग of the Nepal Panchanga Nirnayak Bikas Samiti, the government’s calendar committee ([npns.gov.np](https://npns.gov.np/)). It publishes each year in its first weeks, so a year still to come has month lengths marked `predicted` and no tithis. The past years come from published tables.

## What happens by itself

Every Monday at 7:00 in the morning in Kathmandu, and every day in April and May, [the calendar run](.github/workflows/calendar.yml) looks at the committee’s site. When a new Panchanga is there, it:

1. reads the number printed for every day, by its shape;
2. checks each one against the days of the English calendar, the end times printed beside it, and a calculation by the Surya Siddhanta, the committee’s own method;
3. puts the year into `calendar.txt`, raises the issue number by one, and signs the file.

Nothing is guessed. If one day doesn’t fit, the whole year is refused and phones keep the calendar they have. Then the run opens an [issue](../../issues) here that says what is wrong. It does the same when the site can’t be read for three weeks, or when a year is a month old and still not here. While that issue is open, another problem is added to it.

The program that opens the PDFs runs on a separate machine without the key, so a harmful PDF can’t take it. From there only this year and the next are taken, and only with the tithi of every day, which the calculation then checks.

**If the runs themselves stop,** nobody is told, because an issue is opened only by a run. So every run leaves its day as `last_run` in [sources.json](sources.json), also when the site is down. When that day is more than two weeks old, open [the calendar run](../../actions/workflows/calendar.yml), press “Enable workflow” if it is there, and then “Run workflow”. GitHub [stops timed runs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows) in a public repository where nothing happens for 60 days. The day that each run leaves is a change, so that shouldn’t happen here.

## Correcting it by hand

1. Open [calendar.txt](calendar.txt), press the pencil, and change what is wrong.
2. Raise the number after `issue` on the second line by one. Phones ignore a file that isn’t newer.
3. Press “Commit changes”. A few minutes later the signed file follows, or an issue says why not.

A tithi that the calculation rules out is refused here too.

## The key

The private half is only in the secret `CALENDAR_KEY` of this repository’s environment `calendar-key`. It never goes into a file, an issue or a chat. Whoever has it could sign a false calendar.

As a secret of the whole repository, anybody who may write to any of its branches could take it. In an environment that only the branch `main` may use, they can’t. This is how it gets there, in this order:

1. Open Settings → Environments → `calendar-key`. GitHub makes it by itself at the next run, but without a rule. If it isn’t there yet, press “New environment” and give it that name.
2. Under “Deployment branches and tags” choose “Selected branches and tags”, and add the branch `main`. Without this rule every branch can still use the key.
3. Under “Environment secrets” add `CALENDAR_KEY` with the private half.
4. Open the calendar run and press “Run workflow”. It has to end green.
5. Only then delete `CALENDAR_KEY` under Settings → Secrets and variables → Actions → “Repository secrets”. GitHub never shows a secret again, so nothing may be deleted before the new one has signed.

Changing to another key takes three steps, in this order. Until the last one is done, phones keep the calendar they have.

1. Give the new key a name of its own and put its public half into the app, beside the old one. Phones pick the public half by that name.
2. When most phones have that version, put the new private half into `CALENDAR_KEY`, and its name into `KEY_NAME` in [signing.py](panchanga/signing.py).
3. Start [the calendar run](.github/workflows/calendar.yml). It signs the same calendar again with the new key.

## The format

Plain text, one item per line, single spaces:

```
gharbeti-khata-calendar 1
issue 2
2000 30 32 31 32 31 30 30 30 29 30 29 31 past
…
2083 31 31 32 31 31 31 30 29 30 29 30 30 official
tithi 2083 1 27 28 29 30 1 2 3 4 5 7 8 9 10 11 12 13 14 15 16 17 18 19 19 20 21 22 23 24 25 26 27
…
2084 31 31 32 31 31 30 30 30 29 30 30 30 predicted
signature calendar-1 BASE64
```

- **Each year:** the 12 month lengths from Baisakh to Chaitra, then `past`, `official` or `predicted`. Months have 29 to 32 days, and a year has 365 or 366.
- **tithi:** the year, the month (1 for Baisakh), then the tithi at sunrise in Kathmandu for each day of that month. 1 to 15 are शुक्ल पक्ष, with 15 the full moon; 16 to 30 are कृष्ण पक्ष, with 30 the new moon.
- **signature:** only in the signed file. The name of the key, then an ECDSA signature (P-256, SHA-256) of every byte above that line.

## Changing the program

You need Python 3.12 or newer.

```
python3 -m pip install --target libraries --require-hashes -r requirements-look.txt -r requirements-publish.txt
PYTHONPATH=libraries python3 -m unittest
```

With `REAL_PANCHANGAS=yes`, the tests also download the two real Panchangas and read them again.
