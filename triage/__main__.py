"""Run the whole study in order:  python -m triage   (about 50 minutes)."""
from . import analysis, data, experiments, export_ui, outcomes, train

if __name__ == "__main__":
    data.load_pooled()
    for step in (train, outcomes, analysis, experiments, export_ui):
        print(f"\n===== {step.__name__} =====")
        step.main()
