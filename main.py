import multiprocessing
import hashlib
import time
import logging


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(processName)s] %(message)s",
    datefmt="%H:%M:%S",
)


def sha256(data):
    return hashlib.sha256(data.encode()).hexdigest()


class HTLC:
    def __init__(self, sender, receiver, amount, hashlock, timelock):
        self.sender = sender
        self.receiver = receiver
        self.amount = amount
        self.hashlock = hashlock
        self.timelock = timelock
        self.claimed = False

    def claim(self, secret):
        if self.claimed:
            return False

        if sha256(secret) == self.hashlock:
            self.claimed = True
            logging.info(f"{self.receiver} claimed {self.amount} from {self.sender}")
            return True

        return False

    def refund(self):
        if not self.claimed and time.time() > self.timelock:
            self.claimed = True
            logging.info(f"{self.sender} refunded {self.amount}")
            return True

        return False


def alice(htlc_ca, secret, secret_holder):
    logging.info("Alice started")

    time.sleep(2)

    if htlc_ca.claim(secret):
        logging.info("Alice received money from Charlie")

    secret_holder["secret"] = secret
    logging.info("Alice revealed secret")


def bob(htlc_ab, secret_holder):
    logging.info("Bob started")

    while secret_holder.get("secret") is None:
        time.sleep(0.5)

    secret = secret_holder["secret"]

    if htlc_ab.claim(secret):
        logging.info("Bob received money from Alice")


def charlie(htlc_bc, secret_holder):
    logging.info("Charlie started")

    while secret_holder.get("secret") is None:
        time.sleep(0.5)

    secret = secret_holder["secret"]

    if htlc_bc.claim(secret):
        logging.info("Charlie received money from Bob")


if __name__ == "__main__":

    manager = multiprocessing.Manager()
    secret_holder = manager.dict()
    secret_holder["secret"] = None

    secret = "super_secret_value"
    hashlock = sha256(secret)

    htlc_ab = HTLC("Alice", "Bob", 10, hashlock, time.time() + 20)
    htlc_bc = HTLC("Bob", "Charlie", 15, hashlock, time.time() + 15)
    htlc_ca = HTLC("Charlie", "Alice", 20, hashlock, time.time() + 10)

    p1 = multiprocessing.Process(target=alice, args=(htlc_ca, secret, secret_holder))
    p2 = multiprocessing.Process(target=bob, args=(htlc_ab, secret_holder))
    p3 = multiprocessing.Process(target=charlie, args=(htlc_bc, secret_holder))

    p1.start()
    p2.start()
    p3.start()

    p1.join()
    p2.join()
    p3.join()

    logging.info("Atomic swap finished")