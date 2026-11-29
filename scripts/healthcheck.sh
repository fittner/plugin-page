#!/bin/bash
# Docker-Healthcheck: das Service muss auf /ping mit "pong" antworten.
result=$(curl --fail --silent http://localhost:8080/ping 2>/dev/null)
if [ "$result" == "pong" ] ; then
  exit 0
fi
exit 1
