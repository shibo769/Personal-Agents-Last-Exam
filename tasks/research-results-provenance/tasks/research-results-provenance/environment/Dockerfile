FROM node@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git sudo \
 && rm -rf /var/lib/apt/lists/*

COPY pale/ /opt/pale/
COPY pale-task/ /opt/pale-task/
ENV PALE_ROOT=/opt/pale PALE_TASK_DIR=/opt/pale-task PALE_STATE_DIR=/var/pale/state
RUN if [ ! -s /opt/pale-task/private/history.json ] || [ ! -s /opt/pale-task/task-support.cjs ] || [ ! -s /opt/pale-task/files-service.cjs ]; then \
      echo "Build this task with the LifePack's authoring/build.cjs" >&2; exit 1; \
    fi \
 && bash /opt/pale-task/install.sh
WORKDIR /workspace
