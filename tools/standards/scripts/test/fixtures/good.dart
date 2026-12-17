/// Module: feature_profile / profile_card
/// Card that shows a member's headline. Every colour, size and text style comes from the
/// design_system package, so a redesign changes tokens there and this file stays as it is.
/// Scope: example fixture
import 'package:design_system/design_system.dart';
import 'package:flutter/widgets.dart';

/// Purpose:  Show one member's headline inside a padded card.
/// Scope:    example fixture
class ProfileCard extends StatelessWidget {
  /// Builds the card; headline is plain text, never HTML.
  const ProfileCard({super.key, required this.headline});

  /// The headline shown on the card.
  final String headline;

  /// Purpose:  Lay out the card.
  /// Inputs:   context - build context from the framework.
  /// Output:   the card widget tree.
  /// Errors:   none.
  /// Security: none; text is rendered as text.
  /// Scope:    example fixture
  @override
  Widget build(BuildContext context) {
    // Spacing and text style come from tokens, never from literals.
    return Padding(
      padding: AppSpacing.card,
      child: Text(headline, style: AppText.body),
    );
  }
}
