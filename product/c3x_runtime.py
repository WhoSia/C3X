"""Shared composition root for CLI, browser and MCP; no transport dependency."""
def build_application(engine_path, evaluation_mode="classical", nnue_file=None,
                      analysis_profile="quick", *, maia_checkpoint=None, reason_engine=None,
                      ollama_model=None, ollama_port=11434):
    from c3x_analysis_application import AnalysisApplication, NativeEngineSessions
    from c3x_explain_two_moves import evaluation_profile
    from c3x_depth_stability import depth_profile
    depth_profile(analysis_profile)
    profile = evaluation_profile(evaluation_mode, nnue_file)
    sessions = NativeEngineSessions(engine_path, profile)
    policy = language_model = None
    if maia_checkpoint:
        from c3x_assistant_maia import MaiaPolicy
        policy = MaiaPolicy(maia_checkpoint)
    if ollama_model:
        from c3x_assistant_llm import LocalOllama
        language_model = LocalOllama(ollama_model, ollama_port)
    return AnalysisApplication(sessions, analysis_profile, human_policy=policy,
                               language_model=language_model, reason_engine=reason_engine or engine_path), profile
