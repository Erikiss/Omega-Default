; Omega plugin "research_ledger": the daily digest of the research ledger in Telegram.
; Setup and settings: README.md in this folder.
;
; Settings (config.yaml, environment variable OMEGA_<name> or command line name=value):
;   researchDigestUrl      address of the digest; empty (default) = agent/research.json of
;                          Erikiss/research-ledger through the gateway (Docker) or GitHub
;   researchChat           Telegram group for the daily message, e.g. -1001234567890;
;                          empty (default) = the owner's private chat
;   researchDaily          an (default) | aus - send the digest of each new day once
;   researchMinRelevance   lowest relevance in the daily message, 1-3 (default 2)

!(import! &self (library Omega ./plugins/research_ledger/research_ledger.py))

(= (researchDigestUrl) (empty))
(= (researchChat) (empty))
(= (researchDaily) (empty))
(= (researchMinRelevance) (empty))

(= (loadOmegaPlugin)
    (progn
        (configure researchDigestUrl "")
        (configure researchChat "")
        (configure researchDaily "an")
        (configure researchMinRelevance "2")
        (add-skill
            research-funde
            "Funde des Forschungs-Ledgers (Paper, Beiträge, Links der letzten Tage, bewertet gegen Forschungsprofil und Ankerbefunde). auswahl: top (ab Relevanz 2), alle (ab Relevanz 1), anker, zahlen, die Nummer oder id eines Fundes, oder ein Suchwort."
            (auswahl))
        (add-prompt-extension research-ledger (py-call (research_ledger.prompt_text)))
        (add-heartbeat-listener
            research-ledger
            (|-> ($iter) (research-ledger-check $iter)))
        (log INFO "research-ledger-plugin" "Forschungs-Ledger angebunden")
        ()))

(= (research-funde $auswahl)
    (py-call (research_ledger.finds $auswahl (researchDigestUrl))))

; Runs at the start of every loop iteration; the Python side loads at most once an hour.
(= (research-ledger-check $iteration)
    (let $status (py-call (research_ledger.check (researchDigestUrl) (researchChat) (researchDaily) (researchMinRelevance)))
        (if (== $status "gesendet")
            (log INFO "research-ledger-plugin" "Tagesauszug nach Telegram gesendet")
            ())))
