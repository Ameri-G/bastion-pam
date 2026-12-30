from database import SessionLocal, init_db, Target, AccessRule

# Crée les tables si elles n'existent pas
init_db()

db = SessionLocal()

# On ne crée PLUS d'utilisateurs ici : ils sont authentifiés par l'AD
# et provisionnés automatiquement à la première connexion (JIT).
# seed.py ne s'occupe que de l'inventaire des cibles et des règles d'accès.

if db.query(Target).count() == 0:
    # --- Cible(s) ---
    target = Target(name="PAM-TARGET-LIN-01", ip="198.51.100.10",
                    protocol="ssh", os="Linux")
    db.add(target)
    db.commit()

    # --- Règle d'accès PAR RÔLE (héritage) ---
    # "Tous les utilisateurs de rôle 'admin' accèdent à cette cible."
    # j.martin (admin) la verra ; tout futur admin AD aussi, sans règle nominative.
    db.add(AccessRule(user_id=None, role="admin", target_id=target.id))
    db.commit()

    print("Base remplie : 1 cible, 1 règle d'accès par rôle (admin).")
else:
    print("La base contient déjà des cibles, rien à faire.")

db.close()
