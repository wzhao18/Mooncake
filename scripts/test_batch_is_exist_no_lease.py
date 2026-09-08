#!/usr/bin/env python3
"""Verify that no-lease existence discovery does not pin Mooncake objects."""

import argparse
import os
import time
import uuid

from mooncake.store import MooncakeDistributedStore


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--master", default="127.0.0.1:50051")
    parser.add_argument("--metadata-server", default="http://127.0.0.1:8080/metadata")
    parser.add_argument("--lease-ttl-ms", type=int, default=100)
    args = parser.parse_args()

    store = MooncakeDistributedStore()
    setup_result = store.setup(
        f"no-lease-example-{os.getpid()}",
        args.metadata_server,
        64 * 1024 * 1024,
        16 * 1024 * 1024,
        "tcp",
        "",
        args.master,
    )
    if setup_result != 0:
        raise RuntimeError(f"Mooncake setup failed: {setup_result}")

    namespace = uuid.uuid4().hex
    discovered_key = f"{namespace}:discovered"
    selected_key = f"{namespace}:selected"
    try:
        for key in (discovered_key, selected_key):
            result = store.put(key, b"prefix-cache-checkpoint")
            if result != 0:
                raise RuntimeError(f"put({key}) failed: {result}")

        time.sleep(args.lease_ttl_ms / 1000 + 0.1)
        discovered = store.batch_is_exist_no_lease([discovered_key, selected_key])
        if discovered != [1, 1]:
            raise RuntimeError(f"no-lease discovery failed: {discovered}")

        selected = store.batch_is_exist([selected_key])
        if selected != [1]:
            raise RuntimeError(f"selected-key lease failed: {selected}")

        unselected_remove = store.remove(discovered_key)
        selected_remove = store.remove(selected_key)
        if unselected_remove != 0:
            raise RuntimeError(
                "no-lease discovery unexpectedly protected the unselected "
                f"key: remove returned {unselected_remove}"
            )
        if selected_remove == 0:
            raise RuntimeError("ordinary existence lookup did not grant a lease")

        print("PASS: discovery did not lease candidates; selection leased its key")
    finally:
        store.remove(discovered_key, force=True)
        store.remove(selected_key, force=True)
        store.close()


if __name__ == "__main__":
    main()
