/// Every rule broken on purpose. The test expects exactly the rule set listed in run-tests.js.
import 'package:feature_billing/src/charge.dart';
import 'dart:math';

class PriceBadge extends StatelessWidget {
  Widget build(BuildContext context) {
    print('building');
    final n = Random().nextInt(9);
    final logo = Image.network('https://cdn.example/logo.png');
    return Text('$n', style: TextStyle(fontSize: 14, color: Colors.red));
  }
}
