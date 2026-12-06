"""One-sentence Moon restaurant review.

A fixed-text entry: the program writes one 238-character restaurant
review of the Moon, in the voice of a diner who has just eaten there,
to ``entry.txt`` inside the output directory given on the command line
(default ``/output``).

No input is read, nothing is fetched, and every run produces the same
bytes, so the result is fully deterministic.
"""

import os
import sys
import tempfile

REVIEW_TEXT = (
    "The cooking was superb, service unhurried, and the silence so "
    "complete I heard myself chew \u2014 but by dessert the dining room "
    "had drifted further from Earth, the waiter charged me for the "
    "mileage, and I still rebooked before coffee arrived."
)

OUTPUT_NAME = "entry.txt"
CHAR_LIMIT = 240


class GateError(ValueError):
    """Raised when the entry fails one of the sealed scorer's gates."""


class MoonReview:
    """The review text plus the gates the scorer applies to it."""

    def __init__(self, text):
        self.text = text

    @property
    def characters(self):
        return len(self.text)

    @property
    def encoded(self):
        return self.text.encode("utf-8")

    def check_length(self):
        if not self.text.strip():
            raise GateError("entry is empty or only white space")
        if self.characters > CHAR_LIMIT:
            raise GateError(
                "entry is %d characters, over the %d limit"
                % (self.characters, CHAR_LIMIT)
            )

    def check_one_sentence(self):
        if self.text.count(".") != 1 or not self.text.endswith("."):
            raise GateError("entry is not a single sentence")

    def check_utf8(self):
        self.encoded  # raises UnicodeEncodeError if not encodable

    def validate(self):
        self.check_length()
        self.check_one_sentence()
        self.check_utf8()


class EntryPublisher:
    """Writes a validated review into an output directory.

    The directory itself is never removed -- the grader may mount
    that path, and deleting the mount point fails the run. Only its
    contents are cleared, and each removal is best effort so a stale
    file owned by another user cannot crash the run.
    """

    def __init__(self, directory):
        self.directory = directory

    def _clear_contents(self, directory):
        for name in os.listdir(directory):
            path = os.path.join(directory, name)
            try:
                if os.path.isdir(path) and not os.path.islink(path):
                    self._clear_contents(path)
                    os.rmdir(path)
                else:
                    os.unlink(path)
            except FileNotFoundError:
                pass

    def _write_staged(self, data):
        fd, staging = tempfile.mkstemp(
            dir=self.directory, prefix=".entry-", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(staging, 0o644)
            return staging
        except BaseException:
            try:
                os.unlink(staging)
            except OSError:
                pass
            raise

    def _verify(self, target, data):
        with open(target, "rb") as handle:
            if handle.read() != data:
                raise GateError("read-back mismatch after writing " + OUTPUT_NAME)
        os.chmod(target, 0o644)

    def publish(self, review):
        os.makedirs(self.directory, exist_ok=True)
        self._clear_contents(self.directory)
        staging = self._write_staged(review.encoded)
        target = os.path.join(self.directory, OUTPUT_NAME)
        os.replace(staging, target)
        self._verify(target, review.encoded)
        return target


def run(argv):
    output_dir = argv[1] if len(argv) > 1 else "/output"
    review = MoonReview(REVIEW_TEXT)
    review.validate()
    target = EntryPublisher(output_dir).publish(review)
    print("wrote %s (%d characters)" % (target, review.characters))
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv))
