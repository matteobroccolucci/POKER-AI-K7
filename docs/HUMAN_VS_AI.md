# H2 — Human vs AI

H2 introduce una partita Texas Hold'em No-Limit a turni: un posto è controllato dall'utente, gli altri da agenti automatici con i profili già disponibili nel simulatore.

## Interfaccia web locale

Il progetto include una piccola applicazione HTTP basata esclusivamente sulla standard library Python. Per avviarla nell'ambiente Python in cui è stato clonato il repository:

~~~bash
python -m training.web_app
~~~

Aprire quindi http://127.0.0.1:8765 nel browser. Il server si lega solo a un indirizzo loopback: rifiuta indirizzi di rete pubblici o LAN. Non usa CDN, servizi remoti o dipendenze aggiuntive.

Parametri disponibili:

~~~bash
python -m training.web_app --help
python -m training.web_app --seed 123 --stack 200 --small-blind 1 --big-blind 2 --port 8765
~~~

L'interfaccia offre Fold, Check, Call, Bet, Raise e All-in. Per Bet e Raise l'importo inserito è il totale a cui portare il contributo nella street corrente (raise-to), non l'incremento. Il pannello mostra board, piatto, stack, contributi, azioni e risultato della mano. Al termine è possibile iniziare la mano successiva.

## API Python

~~~python
from simulation.holdem import PlayerSpec
from training.human_vs_ai import HumanVsAITable

table = HumanVsAITable(
    [
        PlayerSpec("hero", 100, "balanced"),
        PlayerSpec("tight_bot", 100, "tight"),
        PlayerSpec("aggressive_bot", 100, "aggressive"),
    ],
    human_id="hero",
    small_blind="0.5",
    big_blind=1,
    seed=42,
)

state = table.snapshot()                  # carte hero, turno e azioni legali
state = table.act("call")                # applica l'azione e fa agire gli AI
state = table.act("raise", amount=4)      # raise-to totale sulla street
state = table.next_hand()                 # disponibile dopo la conclusione
~~~

`HumanVsAISnapshot` è una vista immutabile. Le carte degli avversari sono mascherate durante la mano e restano nascoste anche se l'utente ha foldato; allo showdown sono mostrate solo quelle dei giocatori non foldati, e solo se l'utente è rimasto nella mano. La serializzazione JSON dell'app web usa esclusivamente questo snapshot pubblico.

## Regole e controlli

- Tavoli da 2 a 9 giocatori, stack persistenti, button e bui rotanti.
- Ordine preflop e postflop, check/call/fold, bet/raise-to, all-in e piatti laterali.
- Rilancio minimo pari al big blind o all'ultimo rilancio completo; un all-in corto è ammesso ma non riapre il rilancio per chi ha già agito dopo l'ultimo rilancio completo.
- I turni AI vengono eseguiti automaticamente fino al prossimo turno umano o alla conclusione della mano.
- Il gioco termina quando l'utente è eliminato o restano meno di due giocatori.
- Seed riproducibile e conservazione delle chips verificata nei test.

## Limiti

- Gli avversari usano euristiche basate su profilo e forza della mano, non GTO e non un modello AI addestrato.
- La prima versione non implementa rake, ante, tornei, HUD o statistiche persistenti della sessione.
- L'interfaccia è progettata per localhost e per l'allenamento offline; non si collega a PokerStars o ad altri client, non cattura tavoli live e non fornisce suggerimenti durante il gioco reale.

## Verifica

GitHub Actions run [46251493123](https://github.com/matteobroccolucci/POKER-AI-K7/actions/runs/46251493123): **534 passed** su Ubuntu con Python 3.12.16. La suite include turni e legalità delle azioni, riproducibilità, privacy delle carte, all-in, conservazione delle chips, API HTTP locale e limiti di binding localhost.
