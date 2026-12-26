#!/bin/sh
# put.sh <file> <upload_url>  — PUT an image to a Higgsfield upload_url (must print 200)
curl -sS -X PUT -H "Content-Type: image/png" --data-binary "@$1" -o /dev/null -w '%{http_code}\n' "$2"
