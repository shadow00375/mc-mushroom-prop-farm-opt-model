package com.example.mushroomlogger;

import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.GameRule;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.BlockSpreadEvent;
import org.bukkit.plugin.java.JavaPlugin;


import java.io.BufferedWriter;
import java.io.File;
import java.io.FileWriter;
import java.io.IOException;
import java.text.SimpleDateFormat;
import java.util.Date;

public class MushroomSpreadListener implements Listener {

    private final JavaPlugin plugin;
    private final String runId;
    private BufferedWriter writer;
    private int lineCount = 0;

    // 每写多少行 flush 一次
    private static final int FLUSH_INTERVAL = 100;

    public MushroomSpreadListener(JavaPlugin plugin) {
        this.plugin = plugin;
        // 用启动时间做 run_id，例如 20261020_143025
        this.runId = new SimpleDateFormat("yyyyMMdd_HHmmss").format(new Date());
        initWriter();
    }

    private void initWriter() {
        File dataFolder = plugin.getDataFolder();
        if (!dataFolder.exists()) {
            dataFolder.mkdirs();
        }

        File csvFile = new File(dataFolder, "mushroom_spread_" + runId + ".csv");

        try {
            // true = 追加模式（理论上新文件，但保留追加更安全）
            writer = new BufferedWriter(new FileWriter(csvFile, true));
            writer.write("run_id,timestamp,world,randomTickSpeed,"
                    + "srcX,srcY,srcZ,tgtX,tgtY,tgtZ,type,lightLevel,nearbyMushrooms");
            writer.newLine();
            writer.flush();
            plugin.getLogger().info("CSV file created: " + csvFile.getAbsolutePath());
        } catch (IOException e) {
            plugin.getLogger().severe("Failed to open CSV: " + e.getMessage());
            writer = null;
        }
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onBlockSpread(BlockSpreadEvent event) {
        Block source = event.getSource();
        Block target = event.getBlock();

        Material sourceType = source.getType();
        if (sourceType != Material.BROWN_MUSHROOM && sourceType != Material.RED_MUSHROOM) {
            return;
        }

        World world = source.getWorld();

        int nearbyMushrooms = countNearbyMushrooms(target, sourceType);

        // 修复：使用 GameRule 枚举获取数值型游戏规则
        String randomTickSpeed = String.valueOf(world.getGameRuleValue(GameRule.RANDOM_TICK_SPEED));

        int lightLevel = target.getLightLevel();

        // ... 后续的 CSV 拼接和写入代码保持不变
        String csvLine = runId + ","
                + new Date().toInstant().toString() + ","
                + world.getName() + ","
                + randomTickSpeed + ","
                + source.getX() + "," + source.getY() + "," + source.getZ() + ","
                + target.getX() + "," + target.getY() + "," + target.getZ() + ","
                + sourceType.name() + ","
                + lightLevel + ","
                + nearbyMushrooms;

        writeLine(csvLine);
    }

    /**
     * 统计以 center 为中心，9x9x3 区域内与 type 同种的蘑菇数量。
     * X、Z 方向 ±4 格，Y 方向 ±1 格。
     */
    private int countNearbyMushrooms(Block center, Material type) {
        World world = center.getWorld();
        int count = 0;
        int cx = center.getX();
        int cy = center.getY();
        int cz = center.getZ();

        for (int x = cx - 4; x <= cx + 4; x++) {
            for (int z = cz - 4; z <= cz + 4; z++) {
                for (int y = cy - 1; y <= cy + 1; y++) {
                    if (world.getBlockAt(x, y, z).getType() == type) {
                        count++;
                    }
                }
            }
        }
        return count;
    }

    private synchronized void writeLine(String line) {
        if (writer == null) {
            return;
        }
        try {
            writer.write(line);
            writer.newLine();
            lineCount++;
            if (lineCount % FLUSH_INTERVAL == 0) {
                writer.flush();
            }
        } catch (IOException e) {
            plugin.getLogger().warning("Failed to write CSV: " + e.getMessage());
        }
    }

    public synchronized void close() {
        if (writer != null) {
            try {
                writer.flush();
                writer.close();
            } catch (IOException e) {
                plugin.getLogger().warning("Failed to close CSV: " + e.getMessage());
            }
            writer = null;
        }
    }
}