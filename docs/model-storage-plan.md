# Model storage management plan

The agreed starting point reserves 10 GiB of free space and removes the least recently used model first. Implementation takes place on a dedicated Git branch.

## Motivation

The Qwen Coder 32B download on the first GPU server stopped because the disk could not hold about 65.5 GB of model weights. At that point 41.9 GB was cached and 5.9 GB was free. The dashboard should detect this situation before starting a download and help the operator decide which models to keep.

Hugging Face downloads go into the `/hf/hub` cache. Preparing ComfyUI weights also creates a copy in `/comfy-models`. These Docker volumes can share a disk or use separate disks. A model's space requirements include both downloads and any local copies. [Current operations guide](operations.md#persistent-data-and-upgrades)

## Dashboard

Add a **Disk space and models** section showing:

- Free and total capacity on model disks and the space used by models. Show the cache and ComfyUI model directory separately when they use different disks. Count free space once when they share a disk.
- Model name or Hugging Face ID, occupied disk space, last use, and status. Statuses are **active**, **ready**, **incomplete**, and **unrecognized**. Show separate space figures for the download cache and any ComfyUI copy in the model details.
- Estimated remaining download and copy space for the selected model. If the model won't fit, show the shortfall and which stored models could free space.

In the earlier Qwen case, the dashboard would have shown about 42 GB cached, about 24 GB left to download, and about 6 GB free. The partially downloaded model would have appeared in the list with its own status.

## Check space before downloading

1. Query Hugging Face for the selected revision's files and sizes. Estimate remaining space based on files already on disk and resumable downloads. Include a potential second copy for ComfyUI and peak space while copying.
2. Compare the estimate with free space on the destination disk. Start with a **10 GiB reserve** per model disk. Allow cached models to start when below the reserve if startup requires no new downloads.
3. Check before stopping the current environment so a shortfall does not interrupt an active model. Recheck just before downloading or copying large files. If the estimate is unreliable, show that information is unavailable and skip automatic deletion. Handle out-of-space write failures so downloads can resume later.

## Deletion rules

Start with **manual deletion**. Show the model and estimated space to be freed before confirmation. Allow cleanup of an incomplete download once it has stopped. Offer **automatic deletion** of complete models as an opt-in setting. It defaults to off and runs only during a new download's space check.

- **Oldest** means the model whose last successful start was longest ago. This keeps older but frequently used models. Record start times per model. Identify existing models with unknown history and exclude them from automatic deletion until their status and usage history are known.
- Only allow automatic deletion of positively identified, complete models downloaded by the dashboard. Protect the active model, the selected model, and incomplete downloads. Users can also pin a model. Keep manually copied weights and ComfyUI workflows, inputs, and outputs.
- Remove only enough eligible models, starting with the oldest, to fit the download and reserve. First check whether the deletions would free enough on the affected disk. If deleting every eligible model would still leave a shortfall, leave them in place and show the remaining space needed.
- Keep shared weights while another retained revision or model references them. Delete a ComfyUI copy only if it can be traced to a managed download and will free space on the affected disk. Recheck actual free space after each deletion and show which models were removed.

## Implementation sequence

1. **Dashboard and space checks.** Read free space and existing cache data in the backend and expose it to authenticated users. Show estimates and reject starts if the model won't fit.
2. **Manual deletion.** Use the same recognition and protection rules as automatic deletion. Reuse the start and stop operation lock so deletion and model switching cannot modify the same files concurrently.
3. **Optional automatic deletion.** Add pinning, usage history, and deletion events. Reuse the manual deletion operation. Store settings and usage history in the existing dashboard state volume.

## Acceptance tests

- Existing models and partial downloads appear after upgrading. On a shared disk, count free space once. On separate disks, attribute download and copy estimates to the correct disk.
- Reject a download like the Qwen example before it fills the disk or stops the active model. Resume partial downloads once enough space is available.
- Automatic deletion is off by default. When enabled it picks the least recently used eligible model and stops as soon as enough space is available. If deletions would be insufficient, keep all models.
- Automatic deletion protects active, pinned, incomplete, and unrecognized models. Shared files, manually copied weights, and ComfyUI outputs are preserved. After an interrupted deletion, the dashboard reflects the disk's actual contents.
- Test deletion and disk space errors using a synthetic cache and scratch disk first. On the GPU server, begin with read-only checks of free space and the model list.

Optional automatic deletion is included in the same implementation as manual deletion. Enable it separately in the dashboard.
