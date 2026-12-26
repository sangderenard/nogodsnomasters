@echo off
set TEMP=F:\scratch\modal-worker\fuse\tmp
set TMP=%TEMP%
cd /d F:\scratch\modal-worker\fuse
run\fuse_paths.exe F:/scratch/modal-worker/fuse/repo F:/scratch/modal-worker/pather.state F:/scratch/modal-worker/fuse/list.txt F:/scratch/modal-worker/fuse/shown-%1 %1
