# JNA + UniFFI bindings are accessed reflectively from native code.
-keep class com.sun.jna.** { *; }
-keepclassmembers class * extends com.sun.jna.** { public *; }
-keep class uniffi.dad_core.** { *; }
-dontwarn java.awt.**
