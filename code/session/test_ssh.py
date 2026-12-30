import paramiko

# --- Paramètres de connexion à la cible ---
TARGET_HOST = "198.51.100.10"          # PAM-TARGET-LIN-01
TARGET_PORT = 22
TARGET_USER = "pam-target-01"      
TARGET_PASSWORD = "..."   

# --- Création du client SSH ---
client = paramiko.SSHClient()

# Accepte automatiquement la clé d'hôte de la cible.
# (En production on vérifierait cette clé — voir explication plus bas.)
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

try:
    print(f"[*] Connexion SSH vers {TARGET_USER}@{TARGET_HOST}...")
    client.connect(
        hostname=TARGET_HOST,
        port=TARGET_PORT,
        username=TARGET_USER,
        password=TARGET_PASSWORD,
        timeout=10,
    )
    print("[+] Connexion SSH etablie !")

    # --- Exécution de quelques commandes sur la cible ---
    for commande in ["hostname", "whoami", "ip a | grep ens33"]:
        stdin, stdout, stderr = client.exec_command(commande)
        resultat = stdout.read().decode().strip()
        print(f"    $ {commande}")
        print(f"      -> {resultat}")

    client.close()
    print("[+] Session fermee proprement.")

except Exception as e:
    print(f"[!] ECHEC : {e}")
