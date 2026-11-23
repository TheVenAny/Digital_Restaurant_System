import 'package:flutter/material.dart';

import 'workspace_auth.dart';

typedef WorkspaceBuilder =
    Widget Function(
      BuildContext context,
      WorkspaceSession session,
      VoidCallback signOut,
    );

class OperationalWorkspaceEntry extends StatefulWidget {
  const OperationalWorkspaceEntry({
    required this.role,
    required this.authenticator,
    required this.workspaceBuilder,
    super.key,
  });

  final WorkspaceRole role;
  final WorkspaceAuthenticator authenticator;
  final WorkspaceBuilder workspaceBuilder;

  @override
  State<OperationalWorkspaceEntry> createState() =>
      _OperationalWorkspaceEntryState();
}

class _OperationalWorkspaceEntryState extends State<OperationalWorkspaceEntry> {
  final _formKey = GlobalKey<FormState>();
  final _tokenController = TextEditingController();
  final _locationController = TextEditingController();
  bool _obscureToken = true;
  bool _isSigningIn = false;
  String? _error;
  WorkspaceSession? _session;

  @override
  void dispose() {
    _tokenController.dispose();
    _locationController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final session = _session;
    if (session != null) {
      return widget.workspaceBuilder(context, session, _signOut);
    }

    return Scaffold(
      appBar: AppBar(title: Text('${widget.role.label} sign in')),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 520),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Icon(
                      widget.role == WorkspaceRole.manager
                          ? Icons.manage_accounts_outlined
                          : Icons.badge_outlined,
                      size: 64,
                    ),
                    const SizedBox(height: 20),
                    Text(
                      '${widget.role.label} access',
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      'Use an access token issued by the configured identity '
                      'provider. The backend rechecks your current role and '
                      'location grant on every protected operation.',
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 24),
                    TextFormField(
                      key: const Key('workspace-location-field'),
                      controller: _locationController,
                      decoration: const InputDecoration(
                        labelText: 'Assigned location ID',
                        border: OutlineInputBorder(),
                      ),
                      textInputAction: TextInputAction.next,
                      validator: (value) =>
                          value == null || value.trim().isEmpty
                          ? 'Location ID is required'
                          : null,
                    ),
                    const SizedBox(height: 16),
                    TextFormField(
                      key: const Key('workspace-token-field'),
                      controller: _tokenController,
                      obscureText: _obscureToken,
                      enableSuggestions: false,
                      autocorrect: false,
                      decoration: InputDecoration(
                        labelText: 'Access token',
                        border: const OutlineInputBorder(),
                        suffixIcon: IconButton(
                          tooltip: _obscureToken ? 'Show token' : 'Hide token',
                          onPressed: () =>
                              setState(() => _obscureToken = !_obscureToken),
                          icon: Icon(
                            _obscureToken
                                ? Icons.visibility_outlined
                                : Icons.visibility_off_outlined,
                          ),
                        ),
                      ),
                      validator: (value) =>
                          value == null || value.trim().isEmpty
                          ? 'Access token is required'
                          : null,
                      onFieldSubmitted: (_) => _signIn(),
                    ),
                    if (_error case final error?) ...[
                      const SizedBox(height: 16),
                      Semantics(
                        liveRegion: true,
                        child: Text(
                          error,
                          key: const Key('workspace-auth-error'),
                          style: TextStyle(
                            color: Theme.of(context).colorScheme.error,
                          ),
                        ),
                      ),
                    ],
                    const SizedBox(height: 20),
                    FilledButton.icon(
                      key: const Key('workspace-sign-in'),
                      onPressed: _isSigningIn ? null : _signIn,
                      icon: _isSigningIn
                          ? const SizedBox.square(
                              dimension: 18,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Icon(Icons.login),
                      label: Text(
                        _isSigningIn ? 'Checking access…' : 'Continue',
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Future<void> _signIn() async {
    if (_isSigningIn || !(_formKey.currentState?.validate() ?? false)) return;
    setState(() {
      _isSigningIn = true;
      _error = null;
    });
    try {
      final session = await widget.authenticator.authenticate(
        role: widget.role,
        locationId: _locationController.text,
        accessToken: _tokenController.text,
      );
      if (!mounted) return;
      _tokenController.clear();
      setState(() => _session = session);
    } on WorkspaceAuthenticationException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } on Object {
      if (mounted) {
        setState(() => _error = 'Authentication could not be completed.');
      }
    } finally {
      if (mounted) setState(() => _isSigningIn = false);
    }
  }

  void _signOut() {
    setState(() {
      _session = null;
      _error = null;
    });
  }
}
