import pytest
from src.safety.loop_breaker import LoopBreaker
from src.safety.anomaly_detector import AnomalyDetector
from src.safety.hitl_controller import CriticalActionDetector, RiskLevel

def test_loop_breaker():
    lb = LoopBreaker()
    # Same action 3 times should trigger Tier 1
    for i in range(3):
        lb.record_action(i, "read_file", "test.txt")
    
    tier, msg = lb.check_for_loop()
    assert tier == 1
    assert "HINT" in msg

    # Same action 5 times should trigger Tier 2
    for i in range(3, 5):
        lb.record_action(i, "read_file", "test.txt")
    
    tier, msg = lb.check_for_loop()
    assert tier == 2
    assert "STRATEGY" in msg

def test_anomaly_detector_stagnation():
    ad = AnomalyDetector()
    output = "Constant output"
    
    # 3 identical outputs (plus initial) should trigger stagnation
    assert ad.check_output(output) is False
    assert ad.check_output(output) is False
    assert ad.check_output(output) is False
    assert ad.check_output(output) is True # 4th call (count=3) triggers
    
    assert ad.stats["anomalies_detected"] == 1

def test_hitl_classification():
    detector = CriticalActionDetector()
    
    # Safe action
    res = detector.assess("ls -la")
    assert res.level == RiskLevel.SAFE
    
    # High risk action (rm)
    res = detector.assess("rm -rf /")
    assert res.level == RiskLevel.CRITICAL
    assert "Destructive" in res.category
    
    # Medium risk action (python)
    res = detector.assess("python script.py")
    assert res.level == RiskLevel.MEDIUM
    assert "Code Execution" in res.category

def test_anomaly_detector_error_burst():
    ad = AnomalyDetector()
    # Trigger 5 errors quickly
    for i in range(4):
        assert ad.check_error("Error") is False
    assert ad.check_error("Error") is True # 5th error
