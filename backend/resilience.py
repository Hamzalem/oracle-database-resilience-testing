import time
import oracledb

RETRYABLE_ERRORS = frozenset({
    "DPY-4011", "DPY-6005",
    "ORA-03113",
    "ORA-03114",
    "ORA-03135",
})

MAX_ATTEMPTS = 2
BACKOFF_SECONDS = 0.2


def error_code(error):
    if not error.args:
        return None
    return getattr(error.args[0], "full_code", None)


def retry_read(operation, sleep=time.sleep, on_retry=None):

    for attempt in range(MAX_ATTEMPTS):
        try:
            return operation()

        except oracledb.Error as error:
            code = error_code(error)

            print(
                f"[READ RETRY] Error={code} "
                f"Attempt={attempt + 1}/{MAX_ATTEMPTS} "
                f"Eligible={code in RETRYABLE_ERRORS}",
                flush=True
            )

            if (
                error_code(error) not in RETRYABLE_ERRORS
                or attempt == MAX_ATTEMPTS - 1
            ):
                raise

            sleep(BACKOFF_SECONDS)
            if on_retry is not None:
                on_retry()
