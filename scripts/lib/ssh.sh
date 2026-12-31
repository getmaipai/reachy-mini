# Intent: the one SSH setup for the scripts that talk to a robot. Sourced, never run.
# robot_ssh SECONDS sets KEY and the SSH array: no password prompt, and the robot key only when the file is there.
robot_ssh() {
  KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
  SSH=(ssh -o "ConnectTimeout=$1" -o BatchMode=yes)
  [ -f "$KEY" ] && SSH+=(-i "$KEY" -o IdentitiesOnly=yes)
  return 0
}
