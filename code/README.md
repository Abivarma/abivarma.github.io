# The code of the stories

One small Python program for each story: first the failure, then the fix. No API key, no packages, no AI model. Python 3.10 or newer.

```
git clone https://github.com/Abivarma/abivarma.github.io
cd abivarma.github.io/code
python run.py
```

| | What goes wrong | Without the fix | With the fix | Technical name | Story |
|---|---|---|---|---|---|
| 1 | [The customer is paid twice](failures/f01_paid_twice.py) | 1000 paid, 500 owed | 500 paid, 500 owed | idempotency key | [write-up](https://abivarma.github.io/stories/the-it-engineers-ai-cant-replace/), [film](https://youtu.be/uE7_uqgs6A0) |
| 2 | [Nobody can stop the agent](failures/f02_no_stop_button.py) | 5,000 wrong actions in 10 minutes | 60 wrong actions, then the door shuts by itself | kill switch with a rate limit | [write-up](https://abivarma.github.io/stories/45-minutes-460-million-dollars/), [film](https://youtu.be/qSFR4zHekzM) |

The numbers are made up, so that you can check them in your head. A new program comes with every story: https://abivarma.github.io/

I'm Abivarma, a senior data scientist in Bengaluru. Views are my own.
