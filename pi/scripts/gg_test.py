import lcm, sys, time
from mbot_lcm_msgs.mbot_motor_pwm_t import mbot_motor_pwm_t as M
lc = lcm.LCM("udpm://239.255.76.67:7667?ttl=1")
def run(pwm, secs):
    t = time.time()
    while time.time() - t < secs:
        m = M(); m.utime = int(time.time()*1e6); m.pwm = pwm; lc.publish("MBOT_SERVO_CMD", m.encode()); time.sleep(0.05)
    m = M(); m.utime = int(time.time()*1e6); m.pwm = [0.0, 0.0, 0.0]; lc.publish("MBOT_SERVO_CMD", m.encode())
a = [float(x) for x in sys.argv[1:4]]; run(a, float(sys.argv[4]))
print("done", a, sys.argv[4])
