# Mappetit — instruccions per a Claude

Projecte 2 (Web Services) de Computació Distribuïda, UdL 26/27, en parella.
Enunciat: requisits obligatoris A–D, N1–N3; sense mòduls opcionals.

## Context i decisions

@docs/context/decisions.md

Repartiment i tasques pendents: @docs/equip/README-naim.md @docs/equip/README-edu.md

## Comandes

- Arrencar: `make up` · tests: `make test` · lint: `make lint`
- BD: `make mongo-shell` (consola de MongoDB) · `make rs-status` (estat del replica set)
- Índexs nous: afegir-los a `INDEXES` del `models.py` corresponent (es creen en arrencar)

## Regles

- L'enunciat està a docs/context/requisits.md
- Segueix les convencions de `docs/context/decisions.md`.
- Quan es prengui una decisió de disseny nova, afegeix una fila a la taula de decisions
  (data, decisió, motiu, alternatives descartades).
- Quan completis una tasca d'un README d'equip, marca-la amb `[x]`.
- Mai secrets al codi: tot a `.env` / `config.py`, i afegeix la variable a `.env.example`.
- Escriu un docstring d'una línia a cada endpoint i funció pública.
- El report només el toquen els usuaris, tú mai.
- Si els usuaris et demanen "Actualitza documentació", has de actualitzar segon correspongui @docs/equip/README-naim.md i @docs/equip/README-edu.md, @docs/context/decisions.md i @docs/context/requisits.md