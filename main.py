import multiprocessing
import hashlib
import time
import logging
import secrets
import threading


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(processName)s] %(message)s",
    datefmt="%H:%M:%S",
)


def sha256(data):
    return hashlib.sha256(data.encode()).hexdigest()


def make_htlc(manager, sender, receiver, amount, hashlock, timelock):
    d = manager.dict()
    d["sender"] = sender
    d["receiver"] = receiver
    d["amount"] = amount
    d["hashlock"] = hashlock
    d["timelock"] = timelock
    d["claimed"] = False
    return d


def htlc_claim(htlc, secret):
    if htlc["claimed"]:
        return False
    if sha256(secret) == htlc["hashlock"]:
        htlc["claimed"] = True
        logging.info(f"{htlc['receiver']} claimed {htlc['amount']} from {htlc['sender']}")
        return True
    return False


def watch_refund(htlc):
    while not htlc["claimed"]:
        if time.time() > htlc["timelock"]:
            if not htlc["claimed"]:
                htlc["claimed"] = True
                logging.info(f"{htlc['sender']} refunded {htlc['amount']}")
            return
        time.sleep(0.5)


def alice(htlc_ca, htlc_ab, secret, revealed_secrets):
    logging.info("Alice started")

    refund_thread = threading.Thread(target=watch_refund, args=(htlc_ab,), daemon=True)
    refund_thread.start()

    time.sleep(1)

    if htlc_claim(htlc_ca, secret):
        logging.info("Alice claimed from Charlie")
        revealed_secrets["secret"] = secret
        logging.info("Alice revealed secret")

    refund_thread.join()


def bob(htlc_ab, htlc_bc, revealed_secrets):
    logging.info("Bob started")

    refund_thread = threading.Thread(target=watch_refund, args=(htlc_bc,), daemon=True)
    refund_thread.start()

    while revealed_secrets.get("secret") is None:
        if time.time() > htlc_ab["timelock"]:
            logging.info("Bob timed out waiting for secret")
            break
        time.sleep(0.2)

    secret = revealed_secrets.get("secret")
    if secret is not None:
        if htlc_claim(htlc_ab, secret):
            logging.info("Bob claimed from Alice")

    refund_thread.join()


def charlie(htlc_bc, htlc_ca, revealed_secrets):
    logging.info("Charlie started")

    refund_thread = threading.Thread(target=watch_refund, args=(htlc_ca,), daemon=True)
    refund_thread.start()

    while revealed_secrets.get("secret") is None:
        if time.time() > htlc_bc["timelock"]:
            logging.info("Charlie timed out waiting for secret")
            break
        time.sleep(0.2)

    secret = revealed_secrets.get("secret")
    if secret is not None:
        if htlc_claim(htlc_bc, secret):
            logging.info("Charlie claimed from Bob")

    refund_thread.join()


if __name__ == "__main__":
    manager = multiprocessing.Manager()
    revealed_secrets = manager.dict()
    revealed_secrets["secret"] = None

    secret = secrets.token_hex(16)
    hashlock = sha256(secret)

    now = time.time()
    htlc_ab = make_htlc(manager, "Alice", "Bob", 10, hashlock, now + 20)
    htlc_bc = make_htlc(manager, "Bob", "Charlie", 15, hashlock, now + 15)
    htlc_ca = make_htlc(manager, "Charlie", "Alice", 20, hashlock, now + 25)

    p1 = multiprocessing.Process(name="Alice", target=alice, args=(htlc_ca, htlc_ab, secret, revealed_secrets))
    p2 = multiprocessing.Process(name="Bob", target=bob, args=(htlc_ab, htlc_bc, revealed_secrets))
    p3 = multiprocessing.Process(name="Charlie", target=charlie, args=(htlc_bc, htlc_ca, revealed_secrets))

    p1.start()
    p2.start()
    p3.start()

    p1.join()
    p2.join()
    p3.join()

    logging.info("Atomic swap finished")