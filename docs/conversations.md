# Sample conversations

**Hinglish (Ravi, Hindi)**
> Customer: Hi, mera last transaction kya tha?
> Agent: कृपया अपना चार अंकों का पिन बताइए।
> Customer: 1 2 3 4 *(redacted in logs)*
> Agent: धन्यवाद Ravi Kumar, आपकी पहचान हो गई। आपका आखिरी लेनदेन … रुपये का डेबिट था, Groceries।

**English – transfer with confirmation**
> Customer: Send 500 rupees to BV0002
> Agent: Shall I send 500.00 rupees to the account ending 0002? Please say yes or no.
> Customer: Yes
> Agent: The transfer is complete. Your new balance is … rupees.

**Telugu (Lakshmi)**
> Customer: నా బ్యాలెన్స్ ఎంత?
> Agent: దయచేసి మీ నాలుగు అంకెల పిన్ చెప్పండి.
> Customer: 4 3 2 1
> Agent: ధన్యవాదాలు Lakshmi Devi … మీ ఖాతాలో ప్రస్తుత బ్యాలెన్స్ 12,000.00 రూపాయలు.

**Misunderstanding → handoff**
> Customer: *(noisy audio, confidence 0.2)*
> Agent: Sorry, I could not hear that clearly. Could you please say it again?
> Customer: *(noisy again)*
> Agent: I am connecting you to a customer service representative.

Regenerate real transcripts with `python scripts/demo_scenarios.py` and paste them here.
