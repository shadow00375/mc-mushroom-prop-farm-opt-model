package com.example.mushroomlogger;

import org.bukkit.plugin.java.JavaPlugin;

public class MushroomLoggerPlugin extends JavaPlugin {

    private MushroomSpreadListener listener;

    @Override
    public void onEnable() {
        if (!getDataFolder().exists()) {
            getDataFolder().mkdirs();
        }

        listener = new MushroomSpreadListener(this);
        getServer().getPluginManager().registerEvents(listener, this);
        getLogger().info("MushroomLogger enabled. Logging to CSV.");
    }

    @Override
    public void onDisable() {
        if (listener != null) {
            listener.close();
        }
        getLogger().info("MushroomLogger disabled. CSV closed.");
    }
}