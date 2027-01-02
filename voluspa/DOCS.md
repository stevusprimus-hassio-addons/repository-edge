# Voluspa developer preview

The API listens on port 8787 inside the Home Assistant network. No host port is published. Use a test instance and consented pictures.

## Install from Edge

After publication, add `https://github.com/stevusprimus-hassio-addons/repository-edge` under **Settings → Apps → App store → ⋮ → Repositories**. Refresh the store, select **Voluspa**, and install it. Edge versions combine the source version and CI run number, for example `0.6.4-dev.42`. Older installations display a short commit ID until upgraded. They support amd64 and aarch64.

Use a test installation. Configure the API key below before starting. Start in local mode, open the Web UI, enroll a person in **People**, then use **Analyze photos** with a different picture. Check **Events** and **Review** before enabling any automation. A local development installation and an Edge installation have separate data and hostnames. Give each AWS installation a dedicated collection.

## Upgrade and rollback

Before updating, record the installed version and create a Home Assistant backup that includes Voluspa and its data. Keep a copy and the recovery key outside the device. Pause camera triggers and check the number of people, references and saved events. After upgrading, compare the counts, allowing for expired events, and test an upload and a camera trigger. Resume automations after verification.

To roll back, stop the app and restore its pre-upgrade backup on the test instance. Check that the previous image is available and the restored app version and counts match before restarting triggers. Older builds may reject newer databases. Backups contain sensitive data and may restore deleted events. They do not restore the remote AWS collection. Verify the AWS settings and collection ownership before starting a restored AWS installation.

## Home Assistant

Set `api_key` to a random secret of at least 24 printable ASCII characters. Generate one with `openssl rand -hex 32`. Put only permitted camera entity IDs in `cameras`. Restart after changing options. Keep the Supervisor token private. The app uses it for the [Core proxy](https://contributors.home-assistant.io/apps/guides/communication/), which grants administrative access.

Open **Voluspa → Settings → Camera automations → Find cameras**. Discovery reads camera and trigger IDs and camera availability. It takes no snapshots and leaves the allowlist unchanged. Select an allowed camera. **Test snapshot…** opens a confirmation dialog. **Analyze** saves an event, uses the configured provider and can trigger existing automations.

Choose a trigger for the generated YAML.

- A binary sensor requests one snapshot when it switches from off to on.
- A doorbell event entity requests a snapshot for each new timestamp. Use a dedicated entity if your device also reports motion.
- An input button helper lets you test the automation with a manual press.

Leave the cooldown at zero to queue triggers. A positive cooldown ignores additional triggers while the command runs and for the selected number of seconds afterward. Each camera, trigger and transition time gets a distinct request ID.

Optionally generate a persistent notification for unknown faces, any face or recognition failures. Each rule covers all results from the selected camera, including tests. A failed delivery to Home Assistant cannot trigger a notification until delivery succeeds. Use one notification rule per camera. Copy the YAML into the corresponding existing sections, reuse the REST command for additional triggers on that camera, validate the configuration and restart Home Assistant.

Store the full value `Bearer YOUR_KEY` as `voluspa_authorization` in Home Assistant's secrets.yaml. In the manual example below, replace local-voluspa with the installed app ID with underscores converted to hyphens. Replace both entity IDs with your own. The following example belongs in configuration.yaml, merged with any existing sections.

```yaml
rest_command:
  voluspa_door:
    url: "http://local-voluspa:8787/v1/recognize?camera=camera.front_door&request_id={{ request_id }}"
    method: POST
    headers:
      Authorization: !secret voluspa_authorization

automation:
  - alias: Recognize doorbell snapshot
    triggers:
      - trigger: state
        entity_id: binary_sensor.doorbell
        from: "off"
        to: "on"
    actions:
      - action: rest_command.voluspa_door
        data:
          request_id: "{{ ('camera.front_door:' ~ trigger.entity_id ~ ':' ~ trigger.to_state.last_changed.isoformat()) | sha256 }}"
  - alias: Report Voluspa results
    triggers:
      - trigger: event
        event_type: voluspa_result
        event_data:
          source: camera.front_door
    actions:
      - action: persistent_notification.create
        data:
          notification_id: "voluspa_{{ trigger.event.data.event_id }}"
          message: >-
            {{ trigger.event.data.status }}.
            {{ trigger.event.data.faces | count }} faces detected.
```

The example creates notifications outside Voluspa's retention policy. Home Assistant may also record event payloads including names, greeting names and tags.

## Open Web UI

Open Voluspa from Settings → Apps and select **Open Web UI**. Enable **Show in sidebar** for quick access. The panel accepts requests from Supervisor via Ingress. Keep the automation key separate.

- **People** supports multiple JPEG and PNG references per person. Select several files at once or add more in stages. Remove unwanted previews before saving. Use one clear face per picture. Successful uploads are kept if another file fails.
- **Greeting name** optionally sets the name to speak, for example `Alex` for `Alex Example`. Leave it blank to use the full name. You can set it in People or when creating a person in Review. Adding another photo to an existing person preserves the greeting name and tags.
- **Tags** suggests existing labels as you type. Select a suggestion or use the arrow keys and Enter. Enter or comma adds a new chip. Remove chips with × or use Backspace on an empty field. Up to 30 tags are supported per person.
- **Analyze photos** submits one event per uploaded file. A configured camera can also supply one snapshot. **Events** supports name, tag, camera, date, event ID and request ID filtering. Open an event to see the original with optional boxes.
- **Retrying delivery** finds results that Home Assistant has yet to acknowledge. Expand the Home Assistant section in event details to check attempts or choose **Retry delivery now** during backoff. This sends the stored result again with the same event ID. It takes no new photo. Deduplicate automations by event ID in case the original acknowledgement was lost. Delivery confirms receipt only.
- **Review** shows events with unassigned faces. Select a face and save it under a new or existing name. The crop must contain exactly one detectable face. References survive event expiry. Manual assignments are displayed separately from the original automation result.
- **Settings** changes overlay colors and inclusive thresholds. Defaults are red through 20, orange between limits and green from 80. Gray means there is no reference score. Change retention and matching options in the app configuration.

## Local development

After the setup in the repository README, run from the project root in an activated virtual environment. Use a single worker. Run curl from another shell with the same API key.

```sh
export VOLUSPA_DATA="$PWD/local/data"
export VOLUSPA_API_KEY="$(openssl rand -hex 32)"
python -m uvicorn voluspa.api:create_app --factory --port 8787 --no-access-log
```

For Docker, build with `docker build -t voluspa:dev voluspa` and start with `docker run --rm -p 127.0.0.1:8787:8787 -e VOLUSPA_API_KEY -v voluspa-data:/data voluspa:dev`. Local mode works without Core for uploads and polling.

```sh
base=http://127.0.0.1:8787
auth="Authorization: Bearer $VOLUSPA_API_KEY"
curl -fsS "$base/ready"
curl -fsS -H "$auth" --data-binary @local/people/Alex/front.jpg "$base/v1/references?name=Alex"
curl -fsS -H "$auth" --data-binary @local/probes/door.jpg "$base/v1/recognize?request_id=door-1"
curl -fsS -H "$auth" "$base/v1/events/REPLACE_WITH_EVENT_ID"
```

## Home Assistant integration

The [Voluspa custom integration](https://github.com/stevusprimus-hassio-addons/hacs-voluspa) connects with the app API key. Version 0.6.6 adds authenticated `GET /v1/capabilities` for connection checks and profile suggestions. It returns the app identifier, API version, provider, allowed cameras and usable profile IDs. It never triggers a capture.

## API behavior

- GET /health checks worker liveness. GET /ready requires the models and reference gallery. All /v1 routes require the app bearer key.
- POST /v1/references?name=Alex accepts one raw JPEG or PNG with exactly one face. Repeat for more photos. Names currently group references. Use distinct names. Use People to edit names, tags and photos.
- POST /v1/recognize accepts raw JPEG or PNG bytes or a camera query parameter. Maximum 8 MiB and 12 megapixels. Use a unique request_id of 1–128 letters, digits or characters from `_.:-`. Reusing an ID while retained returns the existing event even if the input changes. HTTP 202 returns event_id and request_id. HTTP 429 means 16 jobs are pending.
- GET /v1/events/{event_id} returns queued, completed or failed. Boxes use oriented image pixels. A completed empty array means no faces. Unknown faces have a null name. Confidence is provisional, rounded nonnegative cosine similarity times 100, null without references. It is not a probability. The default minimum similarity is 0.5 and minimum lead over another person is 0.05.
- With Core connected, completed and failed results are posted as voluspa_result. Delivery retries with backoff while retained. Deduplicate by event_id. Camera capture occurs when the worker processes the job.
- SQLite stores original images and metadata unencrypted in /data/voluspa.db. Protect this directory and backups. Completed and failed events expire after retention_days (default 7) or sooner when storage_mb (default 512 MiB) requires oldest-first eviction. The budget counts event image bytes only. References, database overhead and backups are separate. Pending jobs survive restart. Cleanup runs on submission and every five minutes.

### Person details in results

Single captures and sessions include the accepted person's tags and greeting name on each face in the API result and the Home Assistant `voluspa_result` event. For example, these are the identity fields for two faces in one photo.

```json
[
  {"name":"Alex Example","greeting_name":"Alex","tags":["Family","Greet","DoorOpen"]},
  {"name":null,"greeting_name":null,"tags":[]}
]
```

Only an accepted identity receives person details. A rejected candidate remains unknown even if it has the highest score. Use the tags and greeting from the same face when processing group photos. Tag spelling and case are preserved. `Greet` and `DoorOpen` are suggestions. Adding either tag does not play audio or operate a gate.

Event details preserve the values at recognition time. Profile edits and manual review do not rewrite stored results or delivery retries. Older results may lack these fields. Treat missing tags as an empty list. Home Assistant and authorized API clients receive all tags on a match, so avoid sensitive notes in tags. Voluspa keeps this metadata out of Rekognition requests.

## Recognition sessions

Use a session for motion at a doorbell. The ring automation can continue independently. The single-photo endpoint and generated single-shot automations still work as before. Back up app data before upgrading. The first startup migrates SQLite to version 7. Restore the earlier backup if rolling back to an older database reader.

### Saved profiles

Open **Settings → Recognition profiles → New profile**. Choose an allowed camera and set the initial delay, interval and attempt limit. The editor previews the first and last planned capture times. Pick a stable profile ID such as `alp600`. Use 1–48 lowercase letters, digits, hyphens or underscores, starting with a letter.

Saving a profile takes no picture and does not install an automation. Use **Test session… → Start test** to check the saved settings. **Last test** opens its event, including progress and the chosen picture. Test sessions use the configured provider, so AWS charges can apply. They are stored under the usual retention policy and never publish `voluspa_result`. A live motion request during a test starts or joins a separate live session.

For live motion, send this JSON to `POST /v1/sessions` with the app bearer key. Generate a fresh request ID for each movement.

```json
{"profile":"alp600","request_id":"motion-001"}
```

The profile supplies the camera and timing options. Do not mix profile and explicit camera fields. Check the returned event's `profile` and `source` before acting. If multiple profiles use one camera, the first active live session determines the profile and timing for overlapping requests. Editing a profile affects future sessions. Removing it leaves existing sessions and events intact, and new calls to the removed ID return HTTP 404. Removing a camera from the app allowlist blocks new sessions referencing it.

### Explicit camera settings

Send a JSON body to `POST /v1/sessions` with the same bearer key as other API requests. Use an allowlisted camera and a unique request ID for each movement event. Keep that ID stable when retrying the same request.

```json
{
  "camera": "camera.alp_600_profile_0",
  "request_id": "motion-001",
  "initial_delay": 2,
  "interval": 2,
  "max_attempts": 10
}
```

The last three fields are optional. The example shows their defaults. Use whole seconds for the initial delay (0–60) and interval (1–60), and 1–60 attempts. Captures start around seconds 2, 4, …, 20 by default. Slow requests or a busy worker can delay them. Voluspa never runs concurrent attempts for one session. Each attempt can incur AWS charges if cloud recognition is enabled and faces are detected locally.

HTTP 202 returns `session_id` (also the `event_id`), the original `request_id` and `merged`. Additional motion on the same camera joins the running session without extending it or changing its settings. Replaying any of those request IDs returns the same event while retained. A conflicting use on another camera or across session and single-shot APIs returns HTTP 409.

Poll `GET /v1/events/{event_id}` for progress or listen for `voluspa_result`. A queued session exposes `attempts`, `max_attempts` and `next_capture` (Unix seconds). One final result is published per session. Deduplicate delivery retries by event ID. Filter for `session_id` and the expected source to distinguish sessions from manual tests.

| Outcome | Meaning |
| --- | --- |
| `recognized` | At least one person matched. Capture stops immediately and the full frame with all faces is kept. |
| `unknown` | No match. Voluspa keeps the best unknown frame and its original comparisons. |
| `no_face` | At least one successful attempt, no faces. Only event metadata is kept. |
| `failed` | All attempts failed or the session expired without a candidate. Check `error`. |

Unknown pictures are ranked by the best face in each frame using crop size, sharpness and detection confidence. Ties keep the earlier picture. The selected frame's `selected_attempt` and `captured` identify its attempt number and timestamp. `elapsed_ms` covers the session and `failed_attempts` counts errors. Failed captures count toward the limit. The current candidate survives a restart. If a scheduled attempt is more than 30 seconds overdue, the session ends with `expired: true` without taking another picture. Ignore expired and stale results for time-sensitive actions.

## Shadow mode and recognition statistics

On **Overview**, select a recognition profile to narrow the session statistics. Switch **Shadow mode** on to see the actions Voluspa would have proposed. Review the most recent session or expand the list of potential door openings. You can also open individual sessions in Events. The profile filter applies to the Overview statistics and review list. Shadow previews appear in all eligible session details.

The preview runs in the browser using the original result, including names and tags at capture time. Later manual assignments and changed tags do not grant access retroactively. Edit **Greeting templates** with `{name}` for the greeting name (or full name if missing). The browser remembers the switch and templates when local storage is available. The switch defaults to off.

- An accepted face with the exact tag `DoorOpen` proposes one opening per session. Check each potential opening against the picture for false matches.
- `Greet` proposes one greeting per recognized person. The welcome template applies only when that same person also has `DoorOpen`.
- A session with any face proposes one notification, including when everyone is unknown.
- Failed, expired and no-face sessions propose no actions. Uploads, single snapshots and profile tests are outside this preview.

Shadow mode never controls a door, plays audio, sends messages or publishes additional events. Normal capture, the existing `voluspa_result` event and independent automations continue working. Enabling this preview does not disable any existing automation.

Statistics cover retained, finished live sessions. The unknown rate counts sessions with faces but no accepted identity, divided by all sessions with faces. It does not measure identification accuracy. Attempts to match averages the number of capture attempts in recognized sessions. Failed or expired sessions are counted separately.

Starting with 0.6.7, `aws_searches` counts calls to SearchFacesByImage across all attempts, including failed calls and searches for other faces in the same frame. Older sessions without totals are marked as uncounted. SDK retries, collection management and indexing are excluded. Use AWS billing for actual charges.

## Companion App notification pictures

Enable `notification_images` in the app configuration and restart Voluspa. This option defaults to off. Home Assistant needs the local media source and the Companion App needs authenticated access to your server. See [notification attachments](https://companion.home-assistant.io/docs/notifications/notification-attachments/).

For camera results with faces, Voluspa exports a JPEG of the selected frame without overlays, up to 1280 pixels on the longest side. Sessions use the recognized frame or the best unknown frame. Uploads, profile tests, expired sessions, failures and empty results produce no attachment.

Adapt the camera, profile and mobile notification action below. The automation sends text alone if the image is unavailable or expired. Use the event ID to deduplicate retries.

```yaml
alias: Voluspa visitor
triggers:
  - trigger: event
    event_type: voluspa_result
    event_data:
      source: camera.alp_600_profile_0
      profile: alp600
variables:
  result: "{{ trigger.event.data }}"
conditions:
  - condition: template
    value_template: >-
      {{ result.status == 'completed' and not result.expired | default(false)
         and result.faces | default([]) | count > 0 }}
actions:
  - action: notify.mobile_app_your_phone
    data:
      message: "{{ result.faces[0].name or 'Unknown visitor' }}"
      data: >-
        {{ {'image': result.notification_image, 'tag': result.event_id}
           if result.notification_image is defined
           and result.notification_image_expires | default(0) | float(0) > as_timestamp(now())
           else {'tag': result.event_id} }}
```

The app mounts shared media with write access. Enabling this option creates a separate copy in `/media/voluspa-<installation ID>/` outside the event storage budget. Other Home Assistant users and apps with media access may see it. The event carries only a relative media path and Unix expiry time for the attachment. The path can remain in older results after cleanup.

Copies expire after one hour. Voluspa checks at startup and every five minutes while running. Disable the option and restart before uninstalling to clear copies. Backups and phones can retain their own copies.

## Reading a comparison

Overview, Events and Review show the original face boxes and best score. Select a face in Event details to see every reference ranked by cosine similarity, including photos of the same person. For local SFace, similarity is shown as a percentage, not a probability. The card rounds to whole percentages and floors negative scores at zero. The list shows signed values to one decimal place.

The engine extracts one vector per reference. It does not retrain the model. The best photo determines each person's score. The leading person must meet the configured minimum and beat the next distinct person by the configured margin. A tie across people stays unknown. A second photo of the same person never counts as a competing identity.

From 0.2.1, the private breakdown records reference IDs, names, enrollment order, scores and matching thresholds until the event is removed. Deleting a reference removes its image but retains the historical score and name. The list is excluded from automation payloads. Older events show a fresh comparison with the current gallery when the original face box can be reproduced. This leaves the original event untouched.

## Optional Amazon Rekognition

The default provider is `local`. To opt in, go to **Settings → Apps → Voluspa → Configuration**. Enter credentials only in the app options. Keep them out of source control, screenshots and logs. Protect app backups. Cloud processing incurs AWS charges.

| Option | Value |
| --- | --- |
| provider | `local` or `aws` |
| aws_region | Choose before first use. Default `eu-central-1` (Frankfurt). |
| aws_collection_id | A new unique collection ID, for example `voluspa-home`. Leave blank to generate one automatically. |
| aws_access_key_id, aws_secret_access_key | Required for AWS. Use dedicated restricted credentials. |
| aws_session_token | Required only for temporary credentials. Replace them when they expire. |
| detection_threshold | Local YuNet minimum for triggered frames, default 0.85. Lowering it can increase false detections and uploads. |
| aws_threshold | Minimum AWS similarity in percent, default 99.0. |
| aws_margin | Required lead over the next distinct person in percentage points, default 2.0. |

Save and restart. **Enabling aws uploads crops from all saved reference photos**, including future additions. Voluspa creates a new collection using your ID or `voluspa-<uuid>` by default. Use 1–255 letters (A–Z, a–z), digits, underscores, dots or hyphens. The example IAM policy below requires the `voluspa-` prefix. If you choose a different prefix, adjust the policy accordingly. If the ID is already in use, choose a new ID. Once creation succeeds, leave the ID unchanged or blank to keep the same collection. It never imports an existing collection. Keep the same account, region and database. Do not share the collection with another installation, change it manually, or run two copies of a restored database. The local gallery is authoritative. Startup and gallery changes reconcile AWS entries, including deleting remote entries absent locally.

Check Voluspa → Settings for the collection and sync status. Wait for `synced` before testing. If AWS rejects a reference, open the affected profile in People and replace the marked photo. Sync errors block cloud matching. Network and SDK errors retry after five minutes. Restart after correcting configuration errors. Switching back to local disables network calls to AWS. This leaves the AWS collection in place. Local deletions sync when AWS is next enabled. If permanently retiring the app, remove its dedicated collection separately in AWS.

### Data flow

- YuNet checks each trigger locally. No detected face means no image upload. With an empty gallery there is no search. A missed detection cannot be recovered by AWS.
- Each detected face gets a separate JPEG with a small border. The crop may include surrounding details, especially in close-ups. The app does not attach source metadata, names, filenames or tags. For enrollment the only external image ID is the random reference UUID. Crops still contain biometric information. AWS receives image bytes and [stores face vectors in a collection](https://docs.aws.amazon.com/rekognition/latest/dg/collections.html).
- [SearchFacesByImage](https://docs.aws.amazon.com/rekognition/latest/APIReference/API_SearchFacesByImage.html) uses the largest face in a crop. Review crowded scenes carefully. Voluspa ranks returned scores locally using the same best-per-person rule. AWS similarity is normalized to 0–1 in `similarity` and shown on the 0–100 scale in `confidence`. The AWS defaults are starting values, not an assurance of identity. Check `status`, `provider` and the accepted name in automations. Do not unlock a door on a face match alone.
- AWS failures produce failed events without automatic SFace fallback. Historical detail views never trigger cloud searches. Requests still pending at restart use the provider active when processed. Wait for the queue to drain before changing providers.

### IAM policy example

Replace the account number and region. [AWS permissions reference](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazonrekognition.html). After provisioning, remove the first statement and replace the wildcard collection name with the exact ID shown in Settings. No S3 access is required.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "rekognition:CreateCollection",
      "Resource": "*",
      "Condition": {"StringEquals": {"aws:RequestedRegion": "eu-central-1"}}
    },
    {
      "Effect": "Allow",
      "Action": [
        "rekognition:DescribeCollection",
        "rekognition:ListFaces",
        "rekognition:IndexFaces",
        "rekognition:DeleteFaces",
        "rekognition:SearchFacesByImage"
      ],
      "Resource": "arn:aws:rekognition:eu-central-1:123456789012:collection/voluspa-*"
    }
  ]
}
```

## Rebuild the AWS collection

In **Voluspa → Settings → AWS collection**, select **Rebuild AWS collection**. Check the collection ID, region and local reference count before selecting **Confirm rebuild**. Use this only for the collection dedicated to this installation. Every previous AWS face in it will be removed, even if it has no external ID. The collection ID, local photos, tags, profiles and event history stay the same. No extra IAM permissions are needed.

The app queues the job, pauses recognition and sends one freshly encoded crop per local reference with a new UUID. AWS charges may apply. It checks the complete remote inventory before switching the saved UUID mapping, removes the previous entries and verifies the final inventory. Settings shows progress and the last result until the app restarts. An empty local gallery, a changed reference list or an unverified collection blocks a rebuild.

If staging fails, Voluspa attempts to discard only this attempt’s uploads. After the UUID switch, it keeps the new mapping even if cleanup fails. Normal sync reconciles against the committed mapping on failure or restart. If unlinked entries still prevent synchronization, check the collection and retry the rebuild. Never share a collection between installations.

## Review and retention

In **Events**, combine a date, source, result, person and tag. Dates use the browser’s local time. People and tags refer to current profiles. A person and tag filter must match the same face. Use **Select** to choose individual events across pages or **Select page** to replace the selection with the visible completed and failed events. Changing filters clears the selection. Confirming deletion removes event images, their comparisons, review decisions and unsent notifications. Pending jobs and reference photos are excluded.

**Review** shows events with at least one unassigned unknown face. Select a face by its number or box. **Mark as visitor** removes only that face from the review queue. It neither creates a reference nor changes the original recognition result. Find it again under **Events → Visitors** and choose **Return to review**. On new events, the detector score indicates how strongly YuNet detected a face. Identity similarity is a separate comparison against the enrolled gallery. Older events have no saved detector score.

Deleting a profile or its last reference offers a separate, unchecked option to remove linked events. This includes confirmed assignments and accepted matches. A group event is deleted in full. Voluspa checks the selected event IDs again before deleting. Earlier releases stored names instead of permanent links, so the upgrade can only associate historical matches whose recorded names still correspond to an existing profile. Similarity candidates alone do not count as links. Other events may still contain the person or a name in a comparison report. Deletion does not erase backups, logs in other applications or exported copies.

**Settings → Event storage** shows image usage, the configured budget, available disk space and the oldest saved event’s age limit. Adjust `retention_days` and `storage_mb` in the Home Assistant app configuration and restart. Changes apply to existing history. **Run cleanup** immediately applies the configured limits. It does not empty the history. Cleanup also runs at startup, every five minutes and before capture. The worker retries interrupted maintenance after 30 seconds.

Completed and failed events expire oldest first. Event image usage excludes reference photos, SQLite overhead, free pages and other files. SQLite may reuse space internally before releasing it to the filesystem. New captures pause if less than 32 MiB would remain available for database operations. Free space or remove unneeded events if this warning persists. Reference photos survive normal event cleanup.
